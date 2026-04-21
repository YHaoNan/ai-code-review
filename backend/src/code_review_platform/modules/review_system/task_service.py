from __future__ import annotations

from contextlib import contextmanager
import logging
from datetime import datetime
from pathlib import Path
import time
from typing import Any
from urllib.error import HTTPError, URLError

from flask import current_app
from sqlalchemy import func

from ...extensions import db
from .contracts import ConnectorRegistry
from .errors import BadRequestError, CloneError, ConnectorError, FetchDiffError
from .models import PullRequest, ReviewIssue, ReviewTask
from .pipeline import ReviewPipeline

logger = logging.getLogger(__name__)

"""
ReviewTask 业务逻辑层
"""
@contextmanager
def _task_log_file_scope(task: ReviewTask, pr: PullRequest | None):
    project_id = pr.project_id if pr and pr.project_id is not None else 0
    pr_id = pr.id if pr else task.pr_id
    timestamp_ms = int(time.time() * 1000)
    log_dir = Path(current_app.config.get("REVIEW_TASK_LOG_DIR", "logs/review_jobs"))
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{project_id}-{pr_id}-{timestamp_ms}-review-flow.log"

    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s [%(name)s] %(message)s | taskName=%(taskName)s"
        )
    )
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)
    try:
        logger.info(
            "review task file logging enabled",
            extra={"task_id": task.id, "pr_id": pr_id, "log_path": str(log_path)},
        )
        yield
    finally:
        root_logger.removeHandler(handler)
        handler.close()


class ReviewTaskService:
    """
    查询下一个待调度任务
    """
    @staticmethod
    def claim_next_waiting_task() -> ReviewTask | None:
        # End any previous transaction snapshot so each poll sees latest committed WAITING rows.
        db.session.rollback()
        candidate = ReviewTask.query.filter_by(status="WAITING").order_by(ReviewTask.created_at.asc()).first()
        if not candidate:
            db.session.rollback()
            logger.debug("no waiting task to claim")
            return None

        updated = ReviewTask.query.filter_by(id=candidate.id, status="WAITING").update(
            {
                ReviewTask.status: "RUNNING",
                ReviewTask.last_attempt_at: func.now(),
                ReviewTask.attempt_count: ReviewTask.attempt_count + 1,
            },
            synchronize_session=False,
        )
        if updated == 0:
            db.session.rollback()
            logger.info("review task claim lost race", extra={"task_id": candidate.id})
            return None

        db.session.commit()
        claimed = ReviewTask.query.get(candidate.id)
        logger.info("review task claimed", extra={"task_id": candidate.id, "status": claimed.status if claimed else "UNKNOWN"})
        return claimed

    """
    持久化任务工作流结果
    """
    @staticmethod
    def persist_pipeline_result(*, task_id: int, summary_markdown: str, issues: list[dict[str, Any]], dropped_stats_json: dict[str, Any], dropped_reasons_json: dict[str, Any]) -> None:
        task = ReviewTask.query.get(task_id)
        if not task:
            raise BadRequestError("review task not found")

        # Summary text is used for external reporting but intentionally not persisted for now.
        task.dropped_stats_json = dropped_stats_json
        task.dropped_reasons_json = dropped_reasons_json

        ReviewIssue.query.filter_by(task_id=task.id).delete()
        for issue in issues:
            db.session.add(
                ReviewIssue(
                    task_id=task.id,
                    pr_id=task.pr_id,
                    filename=issue["filename"],
                    start_line=issue.get("start_line"),
                    end_line=issue.get("end_line"),
                    category_id=int(issue.get("category_id") or 1),
                    severity_id=int(issue.get("severity_id") or 3),
                    description=str(issue.get("description") or ""),
                    suggestion=str(issue.get("suggestion") or ""),
                    source_slice_index=issue.get("source_slice_index"),
                )
            )

        db.session.commit()
        logger.info("pipeline result persisted", extra={"task_id": task_id, "issue_count": len(issues)})

    @staticmethod
    def mark_task_success(task_id: int, result_markdown: str, report_result: dict[str, Any] | None = None) -> None:
        task = ReviewTask.query.get(task_id)
        if not task:
            raise BadRequestError("review task not found")
        task.status = "SUCCESS"
        # Summary/result markdown are intentionally not persisted.
        task.error_message = None
        if report_result:
            task.external_comment_id = str(report_result.get("external_comment_id") or "") or None
            reported_at_raw = report_result.get("reported_at")
            if isinstance(reported_at_raw, str):
                try:
                    task.reported_at = datetime.fromisoformat(reported_at_raw)
                except ValueError:
                    task.reported_at = datetime.now()
        db.session.commit()

    @staticmethod
    def mark_task_failed(task_id: int, error_message: str) -> None:
        task = ReviewTask.query.get(task_id)
        if not task:
            raise BadRequestError("review task not found")
        task.status = "FAILED"
        task.error_message = error_message
        db.session.commit()
        logger.error("review task marked failed", extra={"task_id": task_id, "error_message": error_message})


class ReviewTaskExecutor:
    def __init__(self, reporter: Any | None = None, max_report_retries: int = 3) -> None:
        self.reporter = reporter
        self.max_report_retries = max_report_retries

    @staticmethod
    def build_mock_result(task: ReviewTask) -> str:
        payload = task.payload_json or {}
        title = payload.get("title") or "Untitled MR"
        return (
            f"- Mock review completed for: **{title}**\n"
            "- 当前为联调阶段，尚未启用 AI 分析\n"
            "- 请确认 Webhook -> 任务执行 -> 评论回写链路正常"
        )

    """
    执行任务
    
    将执行获取任务必要信息，创建日志文件，获取repo connector等必要操作，然后将任务交给ReviewPipeline处理
    """
    def execute_task(self, task: ReviewTask) -> None:
        logger.info("review task execution started", extra={"task_id": task.id, "pr_id": task.pr_id})
        if self.reporter:
            with _task_log_file_scope(task, None):
                self._execute_legacy_with_reporter(task)
            return

        pr = PullRequest.query.get(task.pr_id)
        if not pr:
            ReviewTaskService.mark_task_failed(task.id, "pull request not found")
            return

        try:
            with _task_log_file_scope(task, pr):
                connector = ConnectorRegistry.get_connector(pr.source_type)
                pipeline = ReviewPipeline(connector=connector, settings=current_app.config)

                try:
                    summary_markdown, issues, dropped_stats, dropped_reasons = pipeline.run(pr_id=pr.id, task_id=task.id)
                except (FetchDiffError, CloneError) as exc:
                    ReviewTaskService.mark_task_failed(task.id, str(exc))
                    return
                except Exception as exc:  # noqa: BLE001
                    logger.exception("pipeline execution failed", extra={"task_id": task.id})
                    ReviewTaskService.mark_task_failed(task.id, str(exc))
                    return

                ReviewTaskService.persist_pipeline_result(
                    task_id=task.id,
                    summary_markdown=summary_markdown,
                    issues=issues,
                    dropped_stats_json=dropped_stats,
                    dropped_reasons_json=dropped_reasons,
                )

                last_error = ""
                for attempt in range(1, self.max_report_retries + 1):
                    try:
                        logger.info("finalize.report.attempt", extra={"task_id": task.id, "attempt": attempt})
                        if self.reporter:
                            report_result = self.reporter.report_review_result(task)
                        else:
                            report_result = connector.report_review_result(pr.id, task.id, summary_markdown, issues)
                        ReviewTaskService.mark_task_success(task.id, summary_markdown, report_result=report_result)
                        return
                    except (HTTPError, URLError, TimeoutError, ConnectorError) as exc:
                        db.session.rollback()
                        last_error = str(exc)
                        logger.warning("finalize.report.failed", extra={"task_id": task.id, "attempt": attempt, "error": last_error})
                    except Exception as exc:  # noqa: BLE001
                        db.session.rollback()
                        last_error = str(exc)
                        logger.exception("finalize.report.unexpected_failure", extra={"task_id": task.id, "attempt": attempt})

                ReviewTaskService.mark_task_failed(task.id, last_error or "report failed")
        except Exception:
            logger.exception("review task execute outer failure", extra={"task_id": task.id})
            raise

    def _execute_legacy_with_reporter(self, task: ReviewTask) -> None:
        task.result_markdown = self.build_mock_result(task)
        task.summary_markdown = task.result_markdown
        db.session.commit()

        last_error = ""
        for attempt in range(1, self.max_report_retries + 1):
            try:
                report_result = self.reporter.report_review_result(task) if self.reporter else None
                ReviewTaskService.mark_task_success(task.id, task.result_markdown or "", report_result=report_result)
                return
            except (HTTPError, URLError, TimeoutError, ConnectorError) as exc:
                db.session.rollback()
                last_error = str(exc)
                logger.warning(
                    "legacy.report.failed",
                    extra={"task_id": task.id, "attempt": attempt, "error": last_error},
                )
            except Exception as exc:  # noqa: BLE001
                db.session.rollback()
                last_error = str(exc)
                logger.exception("legacy.report.unexpected_failure", extra={"task_id": task.id, "attempt": attempt})

        ReviewTaskService.mark_task_failed(task.id, last_error or "report failed")

    def run_once(self, batch_size: int = 20) -> int:
        processed = 0
        for _ in range(batch_size):
            task = ReviewTaskService.claim_next_waiting_task()
            if not task:
                break
            self.execute_task(task)
            processed += 1
        logger.info("review executor run_once done", extra={"processed": processed})
        return processed
