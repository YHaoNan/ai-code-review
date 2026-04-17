from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from calendar import monthrange
from typing import Any

from flask import current_app
from sqlalchemy import and_, func, or_
from sqlalchemy.exc import ProgrammingError, OperationalError

from ...extensions import db
from ..config_management.models import IssueCategory, SeverityLevel
from ..project_management.models import Project
from ..review_system.llm_factory import ReviewModelFactory
from ..review_system.models import PullRequest, ReviewIssue
from .models import ManagementDailySummary

SCOPE_PLATFORM = "platform"
SHANGHAI_TZ = timezone(timedelta(hours=8))


@dataclass
class ServiceError(Exception):
    status_code: int
    code: str
    message: str
    details: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        super().__init__(self.message)


class BadRequestError(ServiceError):
    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(400, "BAD_REQUEST", message, details)


def _parse_view_mode(view_mode: str | None) -> str:
    mode = (view_mode or "day").strip().lower()
    if mode not in {"day", "week", "month"}:
        raise BadRequestError("view must be one of day/week/month")
    return mode


def _to_iso_z(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.replace(microsecond=0).isoformat() + "Z"


def _parse_or_today(date_text: str | None) -> date:
    if date_text and date_text.strip():
        try:
            return date.fromisoformat(date_text.strip())
        except ValueError as exc:
            raise BadRequestError("date must be YYYY-MM-DD") from exc
    return datetime.now(SHANGHAI_TZ).date()


def _day_range_utc_for_shanghai(day: date) -> tuple[datetime, datetime]:
    start_local = datetime.combine(day, time.min, tzinfo=SHANGHAI_TZ)
    end_local = datetime.combine(day, time.max, tzinfo=SHANGHAI_TZ).replace(microsecond=999999)
    start_utc = start_local.astimezone(timezone.utc).replace(tzinfo=None)
    end_utc_exclusive = (end_local.astimezone(timezone.utc).replace(tzinfo=None))
    return start_utc, end_utc_exclusive


def _range_utc_for_view_mode(view_mode: str, anchor_day: date) -> tuple[datetime, datetime, date, date]:
    if view_mode == "day":
        start_day = anchor_day
        end_day = anchor_day
    elif view_mode == "week":
        start_day = anchor_day - timedelta(days=anchor_day.weekday())
        end_day = start_day + timedelta(days=6)
    else:
        start_day = anchor_day.replace(day=1)
        end_day = anchor_day.replace(day=monthrange(anchor_day.year, anchor_day.month)[1])

    range_start_utc, _ = _day_range_utc_for_shanghai(start_day)
    _, range_end_utc = _day_range_utc_for_shanghai(end_day)
    return range_start_utc, range_end_utc, start_day, end_day


def _normalize_now_shanghai(now: datetime | None) -> datetime:
    if now is None:
        return datetime.now(SHANGHAI_TZ)
    if now.tzinfo is None:
        return now.replace(tzinfo=SHANGHAI_TZ)
    return now.astimezone(SHANGHAI_TZ)


def _is_missing_table_error(exc: Exception) -> bool:
    if not isinstance(exc, (ProgrammingError, OperationalError)):
        return False
    text = str(exc).lower()
    return "management_daily_summary" in text and "doesn't exist" in text


def _is_in_schedule_window(now_shanghai: datetime) -> bool:
    return now_shanghai.weekday() < 5 and 10 <= now_shanghai.hour < 18


class OverviewMetricsService:
    @staticmethod
    def get_metrics(date_text: str | None, view_mode: str | None = None) -> dict[str, Any]:
        mode = _parse_view_mode(view_mode)
        target_day = _parse_or_today(date_text)
        range_start_utc, range_end_utc, start_day, end_day = _range_utc_for_view_mode(mode, target_day)

        base_filter = and_(ReviewIssue.created_at >= range_start_utc, ReviewIssue.created_at <= range_end_utc)

        total = db.session.query(func.count(ReviewIssue.id)).filter(base_filter).scalar() or 0
        last_event = db.session.query(func.max(ReviewIssue.created_at)).filter(base_filter).scalar()

        by_severity_rows = (
            db.session.query(
                ReviewIssue.severity_id.label("id"),
                SeverityLevel.name.label("name"),
                SeverityLevel.color.label("color"),
                func.count(ReviewIssue.id).label("count"),
            )
            .outerjoin(SeverityLevel, SeverityLevel.id == ReviewIssue.severity_id)
            .filter(base_filter)
            .group_by(ReviewIssue.severity_id, SeverityLevel.name, SeverityLevel.color)
            .order_by(func.count(ReviewIssue.id).desc(), ReviewIssue.severity_id.asc())
            .all()
        )

        by_category_rows = (
            db.session.query(
                ReviewIssue.category_id.label("id"),
                IssueCategory.name.label("name"),
                IssueCategory.color.label("color"),
                func.count(ReviewIssue.id).label("count"),
            )
            .outerjoin(IssueCategory, IssueCategory.id == ReviewIssue.category_id)
            .filter(base_filter)
            .group_by(ReviewIssue.category_id, IssueCategory.name, IssueCategory.color)
            .order_by(func.count(ReviewIssue.id).desc(), ReviewIssue.category_id.asc())
            .all()
        )

        by_project_rows = (
            db.session.query(
                PullRequest.project_id.label("project_id"),
                Project.name.label("project_name"),
                func.count(ReviewIssue.id).label("count"),
            )
            .join(PullRequest, PullRequest.id == ReviewIssue.pr_id)
            .outerjoin(Project, Project.id == PullRequest.project_id)
            .filter(base_filter)
            .group_by(PullRequest.project_id, Project.name)
            .order_by(func.count(ReviewIssue.id).desc(), PullRequest.project_id.asc())
            .limit(10)
            .all()
        )

        pr_filter = and_(PullRequest.created_at >= range_start_utc, PullRequest.created_at <= range_end_utc)
        pr_top_rows = (
            db.session.query(
                PullRequest.project_id.label("project_id"),
                Project.name.label("project_name"),
                func.count(PullRequest.id).label("count"),
            )
            .outerjoin(Project, Project.id == PullRequest.project_id)
            .filter(pr_filter)
            .group_by(PullRequest.project_id, Project.name)
            .order_by(func.count(PullRequest.id).desc(), PullRequest.project_id.asc())
            .limit(10)
            .all()
        )

        return {
            "view": mode,
            "date": target_day.isoformat(),
            "rangeStartDate": start_day.isoformat(),
            "rangeEndDate": end_day.isoformat(),
            "totalIssues": int(total),
            "totalIssuesToday": int(total),
            "bySeverity": [
                {
                    "id": int(row.id),
                    "name": row.name or str(row.id),
                    "color": row.color or "#7D8599",
                    "count": int(row.count),
                }
                for row in by_severity_rows
            ],
            "byCategory": [
                {
                    "id": int(row.id),
                    "name": row.name or str(row.id),
                    "color": row.color or "#7D8599",
                    "count": int(row.count),
                }
                for row in by_category_rows
            ],
            "byProject": [
                {
                    "projectId": int(row.project_id) if row.project_id is not None else None,
                    "projectName": row.project_name or "未关联项目",
                    "count": int(row.count),
                }
                for row in by_project_rows
            ],
            "byProjectPrCount": [
                {
                    "projectId": int(row.project_id) if row.project_id is not None else None,
                    "projectName": row.project_name or "未关联项目",
                    "count": int(row.count),
                }
                for row in pr_top_rows
            ],
            "lastEventAt": _to_iso_z(last_event),
        }


class DailySummaryService:
    @staticmethod
    def get_daily_summary(date_text: str | None) -> dict[str, Any]:
        target_day = _parse_or_today(date_text)
        try:
            row = ManagementDailySummary.query.filter_by(
                summary_date=target_day,
                scope_type=SCOPE_PLATFORM,
            ).first()
        except Exception as exc:  # noqa: BLE001
            if _is_missing_table_error(exc):
                current_app.logger.warning(
                    "management_daily_summary table missing, fallback to empty daily summary"
                )
                return {
                    "date": target_day.isoformat(),
                    "summaryMarkdown": "",
                    "sourceIssueCount": 0,
                    "lastGeneratedAt": None,
                    "status": "skipped",
                }
            raise

        if not row:
            return {
                "date": target_day.isoformat(),
                "summaryMarkdown": "",
                "sourceIssueCount": 0,
                "lastGeneratedAt": None,
                "status": "skipped",
            }

        return {
            "date": target_day.isoformat(),
            "summaryMarkdown": row.summary_markdown or "",
            "sourceIssueCount": int(row.source_issue_count or 0),
            "lastGeneratedAt": _to_iso_z(row.last_generated_at),
            "status": row.status or "skipped",
        }


class DailySummaryJob:
    def run_once(self, now: datetime | None = None) -> dict[str, Any]:
        now_sh = _normalize_now_shanghai(now)
        if not _is_in_schedule_window(now_sh):
            return {"status": "SKIPPED_WINDOW", "now": now_sh.isoformat()}

        summary_day = now_sh.date()
        day_start_utc, day_end_utc = _day_range_utc_for_shanghai(summary_day)

        try:
            row = ManagementDailySummary.query.filter_by(
                summary_date=summary_day,
                scope_type=SCOPE_PLATFORM,
            ).first()
        except Exception as exc:  # noqa: BLE001
            if _is_missing_table_error(exc):
                current_app.logger.warning(
                    "management_daily_summary table missing, skip daily summary job"
                )
                return {
                    "status": "SKIPPED_MISSING_TABLE",
                    "date": summary_day.isoformat(),
                }
            raise
        if row is None:
            row = ManagementDailySummary(
                summary_date=summary_day,
                scope_type=SCOPE_PLATFORM,
                summary_markdown="",
                source_issue_count=0,
                status="skipped",
            )
            db.session.add(row)
            db.session.commit()

        issue_query = (
            db.session.query(
                ReviewIssue.id,
                ReviewIssue.created_at,
                ReviewIssue.filename,
                ReviewIssue.category_id,
                ReviewIssue.severity_id,
                ReviewIssue.description,
                ReviewIssue.suggestion,
                IssueCategory.name.label("category_name"),
                SeverityLevel.name.label("severity_name"),
            )
            .outerjoin(IssueCategory, IssueCategory.id == ReviewIssue.category_id)
            .outerjoin(SeverityLevel, SeverityLevel.id == ReviewIssue.severity_id)
            .filter(ReviewIssue.created_at >= day_start_utc, ReviewIssue.created_at <= day_end_utc)
        )

        if row.last_issue_cursor_created_at is not None:
            cursor_id = int(row.last_issue_cursor_id or 0)
            issue_query = issue_query.filter(
                or_(
                    ReviewIssue.created_at > row.last_issue_cursor_created_at,
                    and_(
                        ReviewIssue.created_at == row.last_issue_cursor_created_at,
                        ReviewIssue.id > cursor_id,
                    ),
                )
            )

        increment_rows = issue_query.order_by(ReviewIssue.created_at.asc(), ReviewIssue.id.asc()).all()

        if not increment_rows:
            row.error_message = None
            if row.status != "ready":
                row.status = "skipped"
            db.session.commit()
            return {
                "status": "SKIPPED_NO_INCREMENT",
                "date": summary_day.isoformat(),
                "sourceIssueCount": int(row.source_issue_count or 0),
            }

        try:
            model = ReviewModelFactory.create_chat_model(current_app.config)
            prompt = self._build_prompt(summary_day, row.summary_markdown or "", increment_rows)
            response = model.invoke(prompt)
            summary_markdown = self._extract_content(response)
            if not summary_markdown:
                raise RuntimeError("empty model response")

            latest = increment_rows[-1]
            row.summary_markdown = summary_markdown
            row.source_issue_count = int(row.source_issue_count or 0) + len(increment_rows)
            row.last_issue_cursor_created_at = latest.created_at
            row.last_issue_cursor_id = int(latest.id)
            row.last_generated_at = datetime.utcnow()
            row.status = "ready"
            row.error_message = None
            db.session.commit()
            return {
                "status": "READY",
                "date": summary_day.isoformat(),
                "sourceIssueCount": int(row.source_issue_count),
                "lastCursorId": int(row.last_issue_cursor_id or 0),
            }
        except Exception as exc:  # noqa: BLE001
            db.session.rollback()
            row = ManagementDailySummary.query.filter_by(
                summary_date=summary_day,
                scope_type=SCOPE_PLATFORM,
            ).first()
            if row is None:
                row = ManagementDailySummary(summary_date=summary_day, scope_type=SCOPE_PLATFORM)
                db.session.add(row)
            row.status = "failed"
            row.error_message = str(exc)[:2000]
            row.last_generated_at = datetime.utcnow()
            db.session.commit()
            return {
                "status": "FAILED",
                "date": summary_day.isoformat(),
                "error": str(exc),
            }

    @staticmethod
    def should_trigger_at(now: datetime | None = None) -> bool:
        now_sh = _normalize_now_shanghai(now)
        return _is_in_schedule_window(now_sh) and now_sh.minute < 5

    @staticmethod
    def _extract_content(response: Any) -> str:
        if response is None:
            return ""
        if isinstance(response, str):
            return response.strip()
        content = getattr(response, "content", None)
        if isinstance(content, str):
            return content.strip()
        return str(response).strip()

    @staticmethod
    def _build_prompt(summary_day: date, previous_summary: str, increment_rows: list[Any]) -> str:
        issue_lines = []
        for row in increment_rows:
            issue_lines.append(
                (
                    f"- issue#{row.id} | created_at={row.created_at.isoformat()}Z | "
                    f"category={row.category_name or row.category_id} | "
                    f"severity={row.severity_name or row.severity_id} | "
                    f"file={row.filename} | desc={row.description} | suggestion={row.suggestion}"
                )
            )

        prev = previous_summary.strip() or "（无）"
        issue_block = "\n".join(issue_lines)
        return (
            "你是代码审查平台的管理助手，请输出中文 Markdown 日总结。\n"
            f"日期（Asia/Shanghai）: {summary_day.isoformat()}\n"
            "要求：\n"
            "1. 只总结新增 issue 反映出的风险态势。\n"
            "2. 输出简洁，包含：总体态势、高风险点、建议动作。\n"
            "3. 不要编造不存在的数据。\n"
            "4. 内容应尽量简单，避免过多细节和冗长描述。\n"
            "5. Markdown 标题只能使用四级及以下（####/#####/######），禁止使用一级到三级标题。\n"
            "6. 禁止使用图片、表格、分割线等语法（如 ![]()、|---|、---/***/___）。\n"
            "7. 仅使用普通段落、列表和必要的代码块。\n\n"
            f"上一版总结：\n{prev}\n\n"
            f"本批新增 issues：\n{issue_block}\n"
        )
