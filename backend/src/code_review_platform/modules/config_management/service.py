from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_

from ...extensions import db
from ..project_management.models import ProjectRule
from .models import (
    IssueCategory,
    OtherConfig,
    Rule,
    RuleReference,
    RuleTag,
    RuleTagRelation,
    SeverityLevel,
)

MAX_PROMPT_LENGTH = 2000
MAX_RULE_CONTENT_LENGTH = 2000
IGNORE_FILES_KEY = "ignorefiles"
COLOR_OPTIONS = [
    {"code": "sunset_orange", "label": "落日橙", "value": "#FF8A65"},
    {"code": "warm_gold", "label": "暖金色", "value": "#F6C343"},
    {"code": "leaf_green", "label": "叶绿色", "value": "#52C41A"},
    {"code": "mint_teal", "label": "薄荷青", "value": "#13C2C2"},
    {"code": "sky_blue", "label": "天空蓝", "value": "#3EA9F5"},
    {"code": "violet_lilac", "label": "紫丁香", "value": "#8A63D2"},
    {"code": "rose_pink", "label": "玫瑰粉", "value": "#EB5B8A"},
    {"code": "stone_gray", "label": "岩灰色", "value": "#7D8599"},
]
ALLOWED_COLOR_VALUES = {item["value"] for item in COLOR_OPTIONS}


class ValidationError(Exception):
    pass


class ConflictError(Exception):
    pass


class NotFoundError(Exception):
    pass


def _require_text(payload: dict[str, Any], field: str, max_length: int | None = None) -> str:
    value = payload.get(field, "")
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} is required")
    value = value.strip()
    if max_length and len(value) > max_length:
        raise ValidationError(f"{field} exceeds {max_length} characters")
    return value


def _require_color(payload: dict[str, Any], field: str = "color") -> str:
    color = _require_text(payload, field)
    if color not in ALLOWED_COLOR_VALUES:
        raise ValidationError(f"{field} is not in allowed color dictionary")
    return color


def _serialize_issue_category(item: IssueCategory) -> dict[str, Any]:
    return {"id": item.id, "name": item.name, "prompt": item.prompt, "color": item.color}


def _serialize_severity(item: SeverityLevel) -> dict[str, Any]:
    return {"id": item.id, "name": item.name, "prompt": item.prompt, "color": item.color}


def _rule_reference_count(rule_id: int) -> int:
    cfg_ref_count = (
        db.session.query(func.count(RuleReference.id))
        .filter(RuleReference.rule_id == rule_id)
        .scalar()
        or 0
    )
    project_ref_count = (
        db.session.query(func.count(ProjectRule.id))
        .filter(ProjectRule.rule_id == rule_id)
        .scalar()
        or 0
    )
    return int(cfg_ref_count) + int(project_ref_count)


def _serialize_rule(item: Rule, tags: list[str] | None = None) -> dict[str, Any]:
    if tags is None:
        tag_rows = (
            db.session.query(RuleTag.name)
            .join(RuleTagRelation, RuleTagRelation.tag_id == RuleTag.id)
            .filter(RuleTagRelation.rule_id == item.id)
            .all()
        )
        tags = [row[0] for row in tag_rows]
    return {
        "id": item.id,
        "name": item.name,
        "summary": item.summary,
        "exclude_file_patterns": item.exclude_file_patterns or [],
        "content": item.content,
        "tags": tags,
        "reference_count": _rule_reference_count(item.id),
    }


class IssueCategoryService:
    @staticmethod
    def list_items() -> list[dict[str, Any]]:
        rows = IssueCategory.query.order_by(IssueCategory.id.desc()).all()
        return [_serialize_issue_category(r) for r in rows]

    @staticmethod
    def create(payload: dict[str, Any]) -> dict[str, Any]:
        item = IssueCategory(
            name=_require_text(payload, "name"),
            prompt=_require_text(payload, "prompt", MAX_PROMPT_LENGTH),
            color=_require_color(payload, "color"),
        )
        db.session.add(item)
        db.session.commit()
        return _serialize_issue_category(item)

    @staticmethod
    def update(item_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        item = IssueCategory.query.get(item_id)
        if not item:
            raise NotFoundError("Issue category not found")
        item.name = _require_text(payload, "name")
        item.prompt = _require_text(payload, "prompt", MAX_PROMPT_LENGTH)
        item.color = _require_color(payload, "color")
        db.session.commit()
        return _serialize_issue_category(item)

    @staticmethod
    def delete(item_id: int) -> None:
        item = IssueCategory.query.get(item_id)
        if not item:
            raise NotFoundError("Issue category not found")
        db.session.delete(item)
        db.session.commit()


class SeverityLevelService:
    @staticmethod
    def list_items() -> list[dict[str, Any]]:
        rows = SeverityLevel.query.order_by(SeverityLevel.id.desc()).all()
        return [_serialize_severity(r) for r in rows]

    @staticmethod
    def create(payload: dict[str, Any]) -> dict[str, Any]:
        item = SeverityLevel(
            name=_require_text(payload, "name"),
            prompt=_require_text(payload, "prompt", MAX_PROMPT_LENGTH),
            color=_require_color(payload, "color"),
        )
        db.session.add(item)
        db.session.commit()
        return _serialize_severity(item)

    @staticmethod
    def update(item_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        item = SeverityLevel.query.get(item_id)
        if not item:
            raise NotFoundError("Severity level not found")
        item.name = _require_text(payload, "name")
        item.prompt = _require_text(payload, "prompt", MAX_PROMPT_LENGTH)
        item.color = _require_color(payload, "color")
        db.session.commit()
        return _serialize_severity(item)

    @staticmethod
    def delete(item_id: int) -> None:
        item = SeverityLevel.query.get(item_id)
        if not item:
            raise NotFoundError("Severity level not found")
        db.session.delete(item)
        db.session.commit()


class RuleService:
    @staticmethod
    def _resolve_tag_ids(tags: list[str]) -> list[int]:
        cleaned = sorted(set([t.strip() for t in tags if isinstance(t, str) and t.strip()]))
        tag_ids: list[int] = []
        for tag_name in cleaned:
            tag = RuleTag.query.filter_by(name=tag_name).first()
            if not tag:
                tag = RuleTag(name=tag_name)
                db.session.add(tag)
                db.session.flush()
            tag_ids.append(tag.id)
        return tag_ids

    @staticmethod
    def _set_rule_tags(rule_id: int, tags: list[str]) -> list[str]:
        RuleTagRelation.query.filter_by(rule_id=rule_id).delete()
        tag_ids = RuleService._resolve_tag_ids(tags)
        for tag_id in tag_ids:
            db.session.add(RuleTagRelation(rule_id=rule_id, tag_id=tag_id))
        db.session.flush()
        rows = RuleTag.query.filter(RuleTag.id.in_(tag_ids)).all() if tag_ids else []
        return [r.name for r in rows]

    @staticmethod
    def list_items(query: str = "", tag: str = "") -> list[dict[str, Any]]:
        q = db.session.query(Rule).distinct()
        if tag.strip():
            q = (
                q.join(RuleTagRelation, RuleTagRelation.rule_id == Rule.id)
                .join(RuleTag, RuleTag.id == RuleTagRelation.tag_id)
                .filter(RuleTag.name.ilike(f"%{tag.strip()}%"))
            )
        if query.strip():
            needle = f"%{query.strip()}%"
            q = q.filter(or_(Rule.name.ilike(needle), Rule.summary.ilike(needle)))
        rules = q.order_by(Rule.id.desc()).all()
        return [_serialize_rule(r) for r in rules]

    @staticmethod
    def create(payload: dict[str, Any]) -> dict[str, Any]:
        name = _require_text(payload, "name")
        summary = _require_text(payload, "summary")
        content = _require_text(payload, "content", MAX_RULE_CONTENT_LENGTH)
        exclude_patterns = payload.get("exclude_file_patterns", [])
        if exclude_patterns is None:
            exclude_patterns = []
        if not isinstance(exclude_patterns, list):
            raise ValidationError("exclude_file_patterns must be an array")
        tags = payload.get("tags", [])
        if tags is None:
            tags = []
        if not isinstance(tags, list):
            raise ValidationError("tags must be an array")

        item = Rule(
            name=name,
            summary=summary,
            content=content,
            exclude_file_patterns=exclude_patterns,
        )
        db.session.add(item)
        db.session.flush()
        resolved_tags = RuleService._set_rule_tags(item.id, tags)
        db.session.commit()
        return _serialize_rule(item, resolved_tags)

    @staticmethod
    def update(item_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        item = Rule.query.get(item_id)
        if not item:
            raise NotFoundError("Rule not found")
        item.name = _require_text(payload, "name")
        item.summary = _require_text(payload, "summary")
        item.content = _require_text(payload, "content", MAX_RULE_CONTENT_LENGTH)
        exclude_patterns = payload.get("exclude_file_patterns", [])
        if not isinstance(exclude_patterns, list):
            raise ValidationError("exclude_file_patterns must be an array")
        item.exclude_file_patterns = exclude_patterns
        tags = payload.get("tags", [])
        if not isinstance(tags, list):
            raise ValidationError("tags must be an array")
        resolved_tags = RuleService._set_rule_tags(item.id, tags)
        db.session.commit()
        return _serialize_rule(item, resolved_tags)

    @staticmethod
    def delete(item_id: int) -> None:
        item = Rule.query.get(item_id)
        if not item:
            raise NotFoundError("Rule not found")
        if _rule_reference_count(item.id) > 0:
            raise ConflictError("referenced rule cannot be deleted")
        RuleTagRelation.query.filter_by(rule_id=item.id).delete()
        db.session.delete(item)
        db.session.commit()


class OtherConfigService:
    @staticmethod
    def get_ignorefiles() -> dict[str, Any]:
        row = OtherConfig.query.filter_by(key=IGNORE_FILES_KEY).first()
        if not row:
            return {"key": IGNORE_FILES_KEY, "value": []}
        return {"key": row.key, "value": row.value or []}

    @staticmethod
    def update_ignorefiles(payload: dict[str, Any]) -> dict[str, Any]:
        value = payload.get("value", [])
        if not isinstance(value, list):
            raise ValidationError("value must be an array")
        row = OtherConfig.query.filter_by(key=IGNORE_FILES_KEY).first()
        if not row:
            row = OtherConfig(key=IGNORE_FILES_KEY, value=value)
            db.session.add(row)
        else:
            row.value = value
        db.session.commit()
        return {"key": row.key, "value": row.value}


class DictionaryService:
    @staticmethod
    def list_colors() -> list[dict[str, str]]:
        return COLOR_OPTIONS
