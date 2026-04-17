from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import re
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import and_, func

from ...extensions import db
from ..config_management.models import IssueCategory, Rule, SeverityLevel
from ..review_system.models import PullRequest, ReviewIssue, ReviewTask
from ..review_system.statuses import ReviewTaskStatus
from .models import (
    Project,
    ProjectIssueCategory,
    ProjectRule,
    ProjectSeverityLevel,
    ProjectTagRelation,
    Tag,
)

MAX_PROMPT_LENGTH = 2000
PROJECT_BIZ_TYPE = "Project"
MAX_TARGET_BRANCH_LENGTH = 200
MAX_FILE_EXCLUDE_PATTERNS_LENGTH = 20000


@dataclass
class ServiceError(Exception):
    status_code: int
    code: str
    message: str
    details: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        super().__init__(self.message)


class ValidationError(ServiceError):
    def __init__(self, message: str, code: str = "VALIDATION_ERROR", details: dict[str, Any] | None = None):
        super().__init__(422, code, message, details)


class BadRequestError(ServiceError):
    def __init__(self, message: str, code: str = "BAD_REQUEST", details: dict[str, Any] | None = None):
        super().__init__(400, code, message, details)


class NotFoundError(ServiceError):
    def __init__(self, message: str, code: str = "RESOURCE_NOT_FOUND", details: dict[str, Any] | None = None):
        super().__init__(404, code, message, details)


class ConflictError(ServiceError):
    def __init__(self, message: str, code: str, details: dict[str, Any] | None = None):
        super().__init__(409, code, message, details)


def _active_project_query():
    return Project.query.filter(Project.deleted_at.is_(None))


def _normalize_name(value: Any, field: str, min_len: int = 1, max_len: int = 100) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a string")
    normalized = value.strip()
    if len(normalized) < min_len or len(normalized) > max_len:
        raise ValidationError(f"{field} length must be between {min_len} and {max_len}")
    return normalized


def _normalize_optional_text(value: Any, field: str, max_len: int = 2000) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a string")
    normalized = value.strip()
    if len(normalized) > max_len:
        raise ValidationError(f"{field} exceeds {max_len} characters")
    return normalized


def _split_csv_text(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item and item.strip()]


def _split_multiline_text(value: str) -> list[str]:
    return [item.strip() for item in value.splitlines() if item and item.strip()]


def _normalize_url(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("repoUrl is required")
    url = value.strip()
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValidationError("repoUrl must be a valid URL")
    return url


def _normalize_target_branches(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, list):
        raise ValidationError("targetBranches must be an array")
    branches: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            raise ValidationError("targetBranches must contain string values")
        branch = item.strip()
        if not branch:
            raise ValidationError("targetBranches cannot contain empty values")
        if len(branch) > MAX_TARGET_BRANCH_LENGTH:
            raise ValidationError(f"targetBranches item exceeds {MAX_TARGET_BRANCH_LENGTH} characters")
        normalized_key = branch.lower()
        if normalized_key in seen:
            raise ValidationError("targetBranches contains duplicate values")
        seen.add(normalized_key)
        branches.append(branch)
    return ",".join(branches)


def _normalize_file_exclude_patterns(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, list):
        raise ValidationError("fileExcludePatterns must be an array")
    rows: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise ValidationError("fileExcludePatterns must contain string values")
        pattern = item.strip()
        if not pattern:
            continue
        try:
            re.compile(pattern)
        except re.error as exc:  # noqa: PERF203
            raise ValidationError(f"invalid fileExcludePatterns regex: {pattern}") from exc
        rows.append(pattern)
    value_text = "\n".join(rows)
    if len(value_text) > MAX_FILE_EXCLUDE_PATTERNS_LENGTH:
        raise ValidationError(f"fileExcludePatterns exceeds {MAX_FILE_EXCLUDE_PATTERNS_LENGTH} characters")
    return value_text


def _normalize_int_list(value: Any, field: str) -> list[int]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError(f"{field} must be an array")
    result: list[int] = []
    seen: set[int] = set()
    for item in value:
        if not isinstance(item, int):
            raise ValidationError(f"{field} must contain integer values")
        if item in seen:
            raise ValidationError(f"{field} contains duplicate values")
        seen.add(item)
        result.append(item)
    return result


def _normalize_tag_names(value: Any) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError("tagNames must be an array")
    names: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            raise ValidationError("tagNames must contain string values")
        normalized = item.strip()
        if not normalized:
            raise ValidationError("tagNames cannot contain empty values")
        if len(normalized) > 50:
            raise ValidationError("tag name exceeds 50 characters")
        if normalized in seen:
            raise ValidationError("tagNames contains duplicate values")
        seen.add(normalized)
        names.append(normalized)
    return names


def _normalize_prompt_items(value: Any, id_field: str) -> list[dict[str, Any]]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError(f"{id_field} prompts must be an array")
    items: list[dict[str, Any]] = []
    seen: set[int] = set()
    for row in value:
        if not isinstance(row, dict):
            raise ValidationError("prompt item must be an object")
        row_id = row.get(id_field)
        prompt = row.get("prompt")
        if not isinstance(row_id, int):
            raise ValidationError(f"{id_field} must be an integer")
        if row_id in seen:
            raise ValidationError(f"duplicate {id_field} in payload")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValidationError("prompt is required")
        prompt_text = prompt.strip()
        if len(prompt_text) > MAX_PROMPT_LENGTH:
            raise ValidationError(f"prompt exceeds {MAX_PROMPT_LENGTH} characters")
        seen.add(row_id)
        items.append({id_field: row_id, "prompt": prompt_text})
    return items


def _serialize_project(project: Project) -> dict[str, Any]:
    return {
        "id": project.id,
        "name": project.name,
        "description": project.description or "",
        "repoUrl": project.repo_url,
        "targetBranches": _split_csv_text(project.target_branches or ""),
        "fileExcludePatterns": _split_multiline_text(project.file_exclude_patterns or ""),
        "repoProvider": project.repo_provider,
        "updatedAt": project.updated_at.isoformat() + "Z",
    }


def _serialize_project_pr(item: PullRequest, task_status: str | None = None) -> dict[str, Any]:
    allowed_statuses = {
        ReviewTaskStatus.WAITING,
        ReviewTaskStatus.RUNNING,
        ReviewTaskStatus.SUCCESS,
        ReviewTaskStatus.FAILED,
    }
    candidate = (task_status or item.status or "").strip().upper()
    resolved_status = candidate if candidate in allowed_statuses else ReviewTaskStatus.WAITING
    return {
        "id": item.id,
        "externalPrId": item.pr_iid,
        "title": item.title,
        "description": str((item.connector_payload_json or {}).get("description") or ""),
        "status": resolved_status,
        "url": item.web_url,
        "isRunning": resolved_status == ReviewTaskStatus.RUNNING,
        "updatedAt": item.updated_at.isoformat() + "Z",
    }


def _serialize_project_issue(
    issue: ReviewIssue,
    pr: PullRequest,
    category_name: str | None,
    severity_name: str | None,
    category_color: str | None,
    severity_color: str | None,
) -> dict[str, Any]:
    return {
        "id": issue.id,
        "prId": pr.id,
        "prTitle": pr.title,
        "prUrl": pr.web_url,
        "filename": issue.filename,
        "startLine": issue.start_line,
        "endLine": issue.end_line,
        "categoryId": issue.category_id,
        "categoryName": category_name or str(issue.category_id),
        "categoryColor": category_color or "#7D8599",
        "severityId": issue.severity_id,
        "severityName": severity_name or str(issue.severity_id),
        "severityColor": severity_color or "#7D8599",
        "description": issue.description,
        "suggestion": issue.suggestion,
        "updatedAt": issue.updated_at.isoformat() + "Z",
    }


def _latest_task_status_by_pr_ids(pr_ids: list[int]) -> dict[int, str]:
    if not pr_ids:
        return {}
    latest_task_subquery = (
        db.session.query(
            ReviewTask.pr_id.label("pr_id"),
            func.max(ReviewTask.id).label("max_task_id"),
        )
        .filter(ReviewTask.pr_id.in_(pr_ids))
        .group_by(ReviewTask.pr_id)
        .subquery()
    )
    task_rows = (
        db.session.query(ReviewTask.pr_id, ReviewTask.status)
        .join(latest_task_subquery, ReviewTask.id == latest_task_subquery.c.max_task_id)
        .all()
    )
    return {row.pr_id: row.status for row in task_rows}


def _require_project(project_id: int) -> Project:
    project = _active_project_query().filter(Project.id == project_id).first()
    if not project:
        raise NotFoundError("Project not found", code="PROJECT_NOT_FOUND")
    return project


def _validate_rule_ids(rule_ids: list[int]) -> None:
    if not rule_ids:
        return
    existing = {
        row[0]
        for row in db.session.query(Rule.id).filter(Rule.id.in_(rule_ids)).all()
    }
    missing = [rule_id for rule_id in rule_ids if rule_id not in existing]
    if missing:
        raise ValidationError("ruleIds contains invalid ids", code="INVALID_RULE_IDS", details={"missingRuleIds": missing})


def _validate_issue_category_prompts(items: list[dict[str, Any]]) -> None:
    if not items:
        return
    ids = [row["issueCategoryId"] for row in items]
    existing = {
        row[0]
        for row in db.session.query(IssueCategory.id).filter(IssueCategory.id.in_(ids)).all()
    }
    missing = [item_id for item_id in ids if item_id not in existing]
    if missing:
        raise ValidationError(
            "issueCategoryPrompts contains invalid ids",
            code="INVALID_ISSUE_CATEGORY_IDS",
            details={"missingIssueCategoryIds": missing},
        )


def _validate_severity_prompts(items: list[dict[str, Any]]) -> None:
    if not items:
        return
    ids = [row["severityLevelId"] for row in items]
    existing = {
        row[0]
        for row in db.session.query(SeverityLevel.id).filter(SeverityLevel.id.in_(ids)).all()
    }
    missing = [item_id for item_id in ids if item_id not in existing]
    if missing:
        raise ValidationError(
            "severityLevelPrompts contains invalid ids",
            code="INVALID_SEVERITY_LEVEL_IDS",
            details={"missingSeverityLevelIds": missing},
        )


def _ensure_uniqueness(name: str, repo_url: str, current_project_id: int | None = None) -> None:
    by_name = _active_project_query().filter(Project.name == name)
    by_repo = _active_project_query().filter(Project.repo_url == repo_url)
    if current_project_id is not None:
        by_name = by_name.filter(Project.id != current_project_id)
        by_repo = by_repo.filter(Project.id != current_project_id)

    if by_name.first():
        raise ConflictError("项目名称已存在", "PROJECT_NAME_CONFLICT")
    if by_repo.first():
        raise ConflictError("仓库地址已存在", "PROJECT_REPO_URL_CONFLICT")


def _resolve_tag_ids(tag_names: list[str]) -> list[int]:
    if not tag_names:
        return []
    existing_rows = (
        Tag.query.filter(and_(Tag.biz_type == PROJECT_BIZ_TYPE, Tag.name.in_(tag_names))).all()
    )
    existing_map = {row.name: row for row in existing_rows}
    tag_ids: list[int] = []
    for name in tag_names:
        tag = existing_map.get(name)
        if not tag:
            tag = Tag(name=name, biz_type=PROJECT_BIZ_TYPE)
            db.session.add(tag)
            db.session.flush()
            existing_map[name] = tag
        tag_ids.append(tag.id)
    return tag_ids


def _replace_relations(
    project_id: int,
    tag_names: list[str],
    rule_ids: list[int],
    issue_category_prompts: list[dict[str, Any]],
    severity_level_prompts: list[dict[str, Any]],
) -> None:
    ProjectTagRelation.query.filter_by(project_id=project_id).delete()
    ProjectRule.query.filter_by(project_id=project_id).delete()
    ProjectIssueCategory.query.filter_by(project_id=project_id).delete()
    ProjectSeverityLevel.query.filter_by(project_id=project_id).delete()

    for tag_id in _resolve_tag_ids(tag_names):
        db.session.add(ProjectTagRelation(project_id=project_id, tag_id=tag_id))

    for rule_id in rule_ids:
        db.session.add(ProjectRule(project_id=project_id, rule_id=rule_id))

    for row in issue_category_prompts:
        db.session.add(
            ProjectIssueCategory(
                project_id=project_id,
                issue_category_id=row["issueCategoryId"],
                prompt=row["prompt"],
            )
        )

    for row in severity_level_prompts:
        db.session.add(
            ProjectSeverityLevel(
                project_id=project_id,
                severity_level_id=row["severityLevelId"],
                prompt=row["prompt"],
            )
        )


def _build_project_detail(project: Project) -> dict[str, Any]:
    tags = (
        db.session.query(Tag.id, Tag.name)
        .join(ProjectTagRelation, ProjectTagRelation.tag_id == Tag.id)
        .filter(ProjectTagRelation.project_id == project.id)
        .order_by(Tag.id.asc())
        .all()
    )
    rules = (
        db.session.query(Rule.id, Rule.name, Rule.summary)
        .join(ProjectRule, ProjectRule.rule_id == Rule.id)
        .filter(ProjectRule.project_id == project.id)
        .order_by(Rule.id.asc())
        .all()
    )
    issue_rows = (
        db.session.query(
            ProjectIssueCategory.issue_category_id,
            ProjectIssueCategory.prompt,
            IssueCategory.name,
            IssueCategory.color,
        )
        .join(IssueCategory, IssueCategory.id == ProjectIssueCategory.issue_category_id)
        .filter(ProjectIssueCategory.project_id == project.id)
        .order_by(ProjectIssueCategory.issue_category_id.asc())
        .all()
    )
    severity_rows = (
        db.session.query(
            ProjectSeverityLevel.severity_level_id,
            ProjectSeverityLevel.prompt,
            SeverityLevel.name,
            SeverityLevel.color,
        )
        .join(SeverityLevel, SeverityLevel.id == ProjectSeverityLevel.severity_level_id)
        .filter(ProjectSeverityLevel.project_id == project.id)
        .order_by(ProjectSeverityLevel.severity_level_id.asc())
        .all()
    )

    return {
        **_serialize_project(project),
        "tags": [{"id": row.id, "name": row.name} for row in tags],
        "rules": [
            {"id": row.id, "name": row.name, "summary": row.summary}
            for row in rules
        ],
        "issueCategoryPrompts": [
            {
                "issueCategoryId": row.issue_category_id,
                "name": row.name,
                "color": row.color,
                "prompt": row.prompt,
            }
            for row in issue_rows
        ],
        "severityLevelPrompts": [
            {
                "severityLevelId": row.severity_level_id,
                "name": row.name,
                "color": row.color,
                "prompt": row.prompt,
            }
            for row in severity_rows
        ],
    }


class ProjectService:
    @staticmethod
    def _normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
        name = _normalize_name(payload.get("name"), "name", min_len=1, max_len=100)
        repo_url = _normalize_url(payload.get("repoUrl"))
        description = _normalize_optional_text(payload.get("description"), "description")
        target_branches = _normalize_target_branches(payload.get("targetBranches", []))
        file_exclude_patterns = _normalize_file_exclude_patterns(payload.get("fileExcludePatterns", []))
        tag_names = _normalize_tag_names(payload.get("tagNames", []))
        rule_ids = _normalize_int_list(payload.get("ruleIds", []), "ruleIds")
        issue_prompts = _normalize_prompt_items(
            payload.get("issueCategoryPrompts", []), "issueCategoryId"
        )
        severity_prompts = _normalize_prompt_items(
            payload.get("severityLevelPrompts", []), "severityLevelId"
        )

        _validate_rule_ids(rule_ids)
        _validate_issue_category_prompts(issue_prompts)
        _validate_severity_prompts(severity_prompts)

        return {
            "name": name,
            "repoUrl": repo_url,
            "description": description,
            "targetBranches": target_branches,
            "fileExcludePatterns": file_exclude_patterns,
            "tagNames": tag_names,
            "ruleIds": rule_ids,
            "issueCategoryPrompts": issue_prompts,
            "severityLevelPrompts": severity_prompts,
        }

    @staticmethod
    def create(payload: dict[str, Any]) -> dict[str, Any]:
        normalized = ProjectService._normalize_payload(payload)
        _ensure_uniqueness(normalized["name"], normalized["repoUrl"])

        project = Project(
            name=normalized["name"],
            description=normalized["description"],
            repo_url=normalized["repoUrl"],
            target_branches=normalized["targetBranches"],
            file_exclude_patterns=normalized["fileExcludePatterns"],
            repo_provider="GITLAB",
        )
        db.session.add(project)
        db.session.flush()

        _replace_relations(
            project.id,
            normalized["tagNames"],
            normalized["ruleIds"],
            normalized["issueCategoryPrompts"],
            normalized["severityLevelPrompts"],
        )
        db.session.commit()
        return _build_project_detail(project)

    @staticmethod
    def update(project_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        project = _require_project(project_id)
        normalized = ProjectService._normalize_payload(payload)
        _ensure_uniqueness(normalized["name"], normalized["repoUrl"], current_project_id=project.id)

        project.name = normalized["name"]
        project.description = normalized["description"]
        project.repo_url = normalized["repoUrl"]
        project.target_branches = normalized["targetBranches"]
        project.file_exclude_patterns = normalized["fileExcludePatterns"]
        project.repo_provider = "GITLAB"

        _replace_relations(
            project.id,
            normalized["tagNames"],
            normalized["ruleIds"],
            normalized["issueCategoryPrompts"],
            normalized["severityLevelPrompts"],
        )

        db.session.commit()
        return _build_project_detail(project)

    @staticmethod
    def detail(project_id: int) -> dict[str, Any]:
        project = _require_project(project_id)
        return _build_project_detail(project)

    @staticmethod
    def soft_delete(project_id: int) -> None:
        project = _require_project(project_id)
        project.deleted_at = datetime.utcnow()
        db.session.commit()

    @staticmethod
    def list_projects(page: int, page_size: int, name: str = "", tag_ids: list[int] | None = None) -> dict[str, Any]:
        q = _active_project_query()
        if name.strip():
            q = q.filter(Project.name.ilike(f"%{name.strip()}%"))

        normalized_tag_ids = sorted(set(tag_ids or []))
        if normalized_tag_ids:
            q = (
                q.join(ProjectTagRelation, ProjectTagRelation.project_id == Project.id)
                .filter(ProjectTagRelation.tag_id.in_(normalized_tag_ids))
                .group_by(Project.id)
                .having(func.count(func.distinct(ProjectTagRelation.tag_id)) == len(normalized_tag_ids))
            )

        total = q.count()
        rows = (
            q.order_by(Project.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        items: list[dict[str, Any]] = []
        for project in rows:
            tag_rows = (
                db.session.query(Tag.id, Tag.name)
                .join(ProjectTagRelation, ProjectTagRelation.tag_id == Tag.id)
                .filter(ProjectTagRelation.project_id == project.id)
                .order_by(Tag.id.asc())
                .all()
            )

            reviewed_pr_count = (
                db.session.query(func.count(PullRequest.id))
                .filter(PullRequest.project_id == project.id)
                .scalar()
                or 0
            )
            recent_pr_rows = (
                PullRequest.query.filter(PullRequest.project_id == project.id)
                .order_by(PullRequest.created_at.desc())
                .limit(20)
                .all()
            )
            status_map = _latest_task_status_by_pr_ids([row.id for row in recent_pr_rows])
            recent_prs = [_serialize_project_pr(row, status_map.get(row.id)) for row in recent_pr_rows]
            running_count = sum(
                1 for row in recent_prs if row["status"] == ReviewTaskStatus.RUNNING
            )
            if running_count > 1:
                recent_prs = recent_prs[:3]
            else:
                recent_prs = recent_prs[:1]

            items.append(
                {
                    "id": project.id,
                    "name": project.name,
                    "description": project.description or "",
                    "repoUrl": project.repo_url,
                    "tags": [{"id": tag.id, "name": tag.name} for tag in tag_rows],
                    "reviewedPrCount": reviewed_pr_count,
                    "latestReviewedPr": recent_prs[0] if recent_prs else None,
                    "latestReviewedPrs": recent_prs,
                    "updatedAt": project.updated_at.isoformat() + "Z",
                }
            )

        return {"page": page, "pageSize": page_size, "total": total, "items": items}


class ProjectPrService:
    @staticmethod
    def list_project_prs(
        project_id: int,
        page: int,
        page_size: int,
        status: str = "",
        keyword: str = "",
    ) -> dict[str, Any]:
        _require_project(project_id)
        rows = (
            PullRequest.query.filter(PullRequest.project_id == project_id)
            .order_by(PullRequest.updated_at.desc(), PullRequest.id.desc())
            .all()
        )
        status_map = _latest_task_status_by_pr_ids([row.id for row in rows])
        keyword_needle = keyword.strip().lower()
        status_filter = status.strip().upper()
        filtered: list[dict[str, Any]] = []
        for row in rows:
            item = _serialize_project_pr(row, status_map.get(row.id))
            if status_filter and item["status"] != status_filter:
                continue
            if keyword_needle:
                title = item["title"].lower()
                description = item["description"].lower()
                if keyword_needle not in title and keyword_needle not in description:
                    continue
            filtered.append(item)

        total = len(filtered)
        start = (page - 1) * page_size
        end = start + page_size

        return {
            "page": page,
            "pageSize": page_size,
            "total": total,
            "items": filtered[start:end],
        }


class ProjectIssueService:
    @staticmethod
    def list_project_issues(
        project_id: int,
        page: int,
        page_size: int,
        pr_id: int | None = None,
        category_id: int | None = None,
        severity_id: int | None = None,
    ) -> dict[str, Any]:
        _require_project(project_id)
        q = (
            db.session.query(
                ReviewIssue,
                PullRequest,
                IssueCategory.name.label("category_name"),
                IssueCategory.color.label("category_color"),
                SeverityLevel.name.label("severity_name"),
                SeverityLevel.color.label("severity_color"),
            )
            .join(PullRequest, PullRequest.id == ReviewIssue.pr_id)
            .outerjoin(IssueCategory, IssueCategory.id == ReviewIssue.category_id)
            .outerjoin(SeverityLevel, SeverityLevel.id == ReviewIssue.severity_id)
            .filter(PullRequest.project_id == project_id)
        )
        if pr_id is not None:
            q = q.filter(ReviewIssue.pr_id == pr_id)
        if category_id is not None:
            q = q.filter(ReviewIssue.category_id == category_id)
        if severity_id is not None:
            q = q.filter(ReviewIssue.severity_id == severity_id)
        total = q.count()
        rows = (
            q.order_by(ReviewIssue.updated_at.desc(), ReviewIssue.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return {
            "page": page,
            "pageSize": page_size,
            "total": total,
            "items": [
                _serialize_project_issue(
                    issue,
                    pr,
                    category_name,
                    severity_name,
                    category_color,
                    severity_color,
                )
                for issue, pr, category_name, category_color, severity_name, severity_color in rows
            ],
        }


class ProjectMetaService:
    @staticmethod
    def get_new_form_init() -> dict[str, Any]:
        issue_categories = IssueCategory.query.order_by(IssueCategory.id.asc()).all()
        severities = SeverityLevel.query.order_by(SeverityLevel.id.asc()).all()
        return {
            "issueCategories": [
                {
                    "issueCategoryId": item.id,
                    "name": item.name,
                    "color": item.color,
                    "prompt": item.prompt,
                }
                for item in issue_categories
            ],
            "severityLevels": [
                {
                    "severityLevelId": item.id,
                    "name": item.name,
                    "color": item.color,
                    "prompt": item.prompt,
                }
                for item in severities
            ],
        }


def parse_pagination_params(page_value: str | None, page_size_value: str | None) -> tuple[int, int]:
    page = int(page_value or 1)
    page_size = int(page_size_value or 20)
    if page < 1:
        raise BadRequestError("page must be >= 1", code="INVALID_PAGE")
    if page_size < 1 or page_size > 100:
        raise BadRequestError("pageSize must be between 1 and 100", code="INVALID_PAGE_SIZE")
    return page, page_size


def parse_tag_ids(raw_tag_ids: str | None) -> list[int]:
    if not raw_tag_ids:
        return []
    values = [item.strip() for item in raw_tag_ids.split(",") if item.strip()]
    try:
        result = [int(item) for item in values]
    except ValueError as exc:
        raise BadRequestError("tagIds must be comma-separated integers", code="INVALID_TAG_IDS") from exc
    if len(result) != len(set(result)):
        raise BadRequestError("tagIds contains duplicate values", code="INVALID_TAG_IDS")
    return result


def parse_optional_int(raw_value: str | None, field: str) -> int | None:
    if raw_value is None or str(raw_value).strip() == "":
        return None
    try:
        return int(raw_value)
    except ValueError as exc:
        raise BadRequestError(f"{field} must be an integer", code="BAD_REQUEST") from exc


def parse_review_status(raw_status: str | None) -> str:
    if not raw_status or not raw_status.strip():
        return ""
    status = raw_status.strip().upper()
    allowed = {
        ReviewTaskStatus.WAITING,
        ReviewTaskStatus.RUNNING,
        ReviewTaskStatus.SUCCESS,
        ReviewTaskStatus.FAILED,
    }
    if status not in allowed:
        raise BadRequestError("invalid status", code="BAD_REQUEST")
    return status
