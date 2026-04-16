from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from flask import current_app

from ...extensions import db
from .models import PullRequest, ReviewTask

SUPPORTED_ACTIONS = {"open", "reopen", "update"}


@dataclass
class ConnectorError(Exception):
    status_code: int
    code: str
    message: str

    def __post_init__(self) -> None:
        super().__init__(self.message)


class UnauthorizedError(ConnectorError):
    def __init__(self, message: str = "Unauthorized webhook token") -> None:
        super().__init__(401, "UNAUTHORIZED", message)


class BadRequestError(ConnectorError):
    def __init__(self, message: str) -> None:
        super().__init__(400, "BAD_REQUEST", message)


class GitLabWebhookService:
    @staticmethod
    def _build_event_id(raw_body: str, headers: dict[str, str]) -> str:
        header_event_id = headers.get("X-Gitlab-Event-UUID", "").strip()
        if header_event_id:
            return header_event_id
        return hashlib.sha256(raw_body.encode("utf-8")).hexdigest()

    @staticmethod
    def _normalize_event(payload: dict[str, Any], raw_body: str, headers: dict[str, str]) -> dict[str, Any]:
        if payload.get("object_kind") != "merge_request":
            raise BadRequestError("object_kind must be merge_request")

        project = payload.get("project") or {}
        attributes = payload.get("object_attributes") or {}
        user = payload.get("user") or {}

        action = str(attributes.get("action") or "").strip().lower()
        if action not in SUPPORTED_ACTIONS:
            return {"ignored": True, "reason": f"unsupported action: {action or 'unknown'}"}

        repo_external_id = str(project.get("id") or "").strip()
        pr_external_id = str(attributes.get("id") or "").strip()
        pr_iid = str(attributes.get("iid") or "").strip()
        if not repo_external_id or not pr_external_id or not pr_iid:
            raise BadRequestError("missing required merge_request/project identifiers")

        last_commit = attributes.get("last_commit") or {}
        last_commit_sha = str(last_commit.get("id") or attributes.get("last_commit_sha") or "")
        now_iso = datetime.now(timezone.utc).isoformat()
        event_id = GitLabWebhookService._build_event_id(raw_body, headers)

        connector_payload_json = {
            "schema_version": 1,
            "description": attributes.get("description") or "",
            "source_branch": attributes.get("source_branch") or "",
            "target_branch": attributes.get("target_branch") or "",
            "commits": payload.get("commits") or [],
            "changed_files": payload.get("changes") or {},
            "diff_refs": attributes.get("diff_refs") or {},
            "action": action,
        }

        return {
            "event_id": event_id,
            "event_time": now_iso,
            "source_type": "gitlab",
            "repo_external_id": repo_external_id,
            "repo_path": str(project.get("path_with_namespace") or ""),
            "repo_http_url": str(project.get("web_url") or ""),
            "pr_external_id": pr_external_id,
            "pr_iid": pr_iid,
            "title": str(attributes.get("title") or ""),
            "web_url": str(attributes.get("url") or ""),
            "author_username": str(user.get("username") or attributes.get("last_commit", {}).get("author", {}).get("name") or "unknown"),
            "idempotency_key": "|".join(
                ["gitlab", repo_external_id, pr_external_id, action, last_commit_sha]
            ),
            "connector_payload_json": connector_payload_json,
        }

    @staticmethod
    def _upsert_pull_request(event: dict[str, Any]) -> PullRequest:
        record = PullRequest.query.filter_by(
            source_type=event["source_type"],
            repo_external_id=event["repo_external_id"],
            pr_external_id=event["pr_external_id"],
        ).first()
        if not record:
            record = PullRequest(
                source_type=event["source_type"],
                repo_external_id=event["repo_external_id"],
                pr_external_id=event["pr_external_id"],
            )
            db.session.add(record)

        record.pr_iid = event["pr_iid"]
        record.title = event["title"]
        record.web_url = event["web_url"]
        record.author_username = event["author_username"]
        record.status = "OPEN"
        record.connector_payload_json = event["connector_payload_json"]
        db.session.flush()
        return record

    @staticmethod
    def persist_event(event: dict[str, Any]) -> tuple[PullRequest, ReviewTask, bool]:
        pr_record = GitLabWebhookService._upsert_pull_request(event)
        existing_task = ReviewTask.query.filter_by(idempotency_key=event["idempotency_key"]).first()
        if existing_task:
            return pr_record, existing_task, False

        task = ReviewTask(
            pr_id=pr_record.id,
            status="WAITING",
            payload_json=event,
            idempotency_key=event["idempotency_key"],
        )
        db.session.add(task)
        db.session.flush()
        return pr_record, task, True

    @staticmethod
    def handle_webhook(headers: dict[str, str], payload: dict[str, Any], raw_body: str) -> dict[str, Any]:
        started = time.perf_counter()
        webhook_token = current_app.config.get("GITLAB_WEBHOOK_TOKEN", "")
        print("config :" + webhook_token)
        print(headers != None)
        print(headers.get("X-Gitlab-Token"))
        if not webhook_token or headers.get("X-Gitlab-Token") != webhook_token:
            raise UnauthorizedError()

        if headers.get("X-Gitlab-Event") != "Merge Request Hook":
            return {"status": "ignored", "reason": "unsupported event"}

        if not isinstance(payload, dict):
            raise BadRequestError("invalid json payload")

        normalized_event = GitLabWebhookService._normalize_event(payload, raw_body, headers)
        if normalized_event.get("ignored"):
            return {"status": "ignored", "reason": normalized_event["reason"]}

        try:
            pr_record, task, created = GitLabWebhookService.persist_event(normalized_event)
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        intake_ms = int((time.perf_counter() - started) * 1000)
        current_app.logger.info(
            "GitLab webhook persisted",
            extra={
                "event_id": normalized_event["event_id"],
                "pr_id": pr_record.id,
                "task_id": task.id,
                "task_created": created,
                "intake_ms": intake_ms,
            },
        )
        return {
            "status": "accepted",
            "taskCreated": created,
            "pullRequestId": pr_record.id,
            "taskId": task.id,
            "intakeMs": intake_ms,
        }


class ReviewTaskService:
    @staticmethod
    def claim_next_waiting_task() -> ReviewTask | None:
        candidate = (
            ReviewTask.query.filter_by(status="WAITING")
            .order_by(ReviewTask.created_at.asc())
            .first()
        )
        if not candidate:
            return None

        updated = (
            ReviewTask.query.filter_by(id=candidate.id, status="WAITING")
            .update(
                {
                    ReviewTask.status: "RUNNING",
                    ReviewTask.last_attempt_at: datetime.utcnow(),
                    ReviewTask.attempt_count: ReviewTask.attempt_count + 1,
                },
                synchronize_session=False,
            )
        )
        if updated == 0:
            db.session.rollback()
            return None

        db.session.commit()
        return ReviewTask.query.get(candidate.id)

    @staticmethod
    def mark_task_success(task_id: int, result_markdown: str) -> None:
        task = ReviewTask.query.get(task_id)
        if not task:
            raise BadRequestError("review task not found")
        task.status = "SUCCESS"
        task.result_markdown = result_markdown
        task.error_message = None
        db.session.commit()

    @staticmethod
    def mark_task_failed(task_id: int, error_message: str) -> None:
        task = ReviewTask.query.get(task_id)
        if not task:
            raise BadRequestError("review task not found")
        task.status = "FAILED"
        task.error_message = error_message
        db.session.commit()


class GitLabReviewReporter:
    def __init__(self, *, api_base_url: str, access_token: str) -> None:
        self.api_base_url = api_base_url.rstrip("/")
        self.access_token = access_token

    def _post_note(self, repo_external_id: str, pr_iid: str, body: str) -> dict[str, Any]:
        endpoint = (
            f"{self.api_base_url}/projects/{quote(repo_external_id, safe='')}/"
            f"merge_requests/{quote(pr_iid, safe='')}/notes"
        )
        payload = json.dumps({"body": body}).encode("utf-8")
        request = Request(
            endpoint,
            method="POST",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "PRIVATE-TOKEN": self.access_token,
            },
        )
        with urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))

    def report_review_result(self, task: ReviewTask) -> None:
        if task.reported_at is not None:
            return

        payload = task.payload_json or {}
        markdown = task.result_markdown or ""
        repo_external_id = str(payload.get("repo_external_id") or "")
        pr_iid = str(payload.get("pr_iid") or "")
        if not repo_external_id or not pr_iid:
            raise BadRequestError("missing repo/pr identifiers for report")

        body = f"## Code Review (Mock)\n\nTask: `{task.id}`\n\n{markdown}"
        self._post_note(repo_external_id, pr_iid, body)

        task.reported_at = datetime.utcnow()
        task.report_fingerprint = f"task:{task.id}"
        db.session.commit()


class ReviewTaskExecutor:
    def __init__(self, reporter: GitLabReviewReporter, max_report_retries: int = 3) -> None:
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

    def execute_task(self, task: ReviewTask) -> None:
        task.result_markdown = self.build_mock_result(task)
        db.session.commit()

        last_error = ""
        for _ in range(self.max_report_retries):
            try:
                self.reporter.report_review_result(task)
                ReviewTaskService.mark_task_success(task.id, task.result_markdown or "")
                return
            except (HTTPError, URLError, TimeoutError, ConnectorError) as exc:
                db.session.rollback()
                last_error = str(exc)
            except Exception as exc:  # pragma: no cover - safety net
                db.session.rollback()
                last_error = str(exc)

        ReviewTaskService.mark_task_failed(task.id, last_error or "report failed")

    def run_once(self, batch_size: int = 20) -> int:
        processed = 0
        for _ in range(batch_size):
            task = ReviewTaskService.claim_next_waiting_task()
            if not task:
                break
            self.execute_task(task)
            processed += 1
        return processed