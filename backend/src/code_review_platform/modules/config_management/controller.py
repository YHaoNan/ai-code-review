from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import IntegrityError

from .service import (
    ConflictError,
    DictionaryService,
    IssueCategoryService,
    NotFoundError,
    OtherConfigService,
    RuleService,
    SeverityLevelService,
    ValidationError,
)

config_management_bp = Blueprint("config_management", __name__, url_prefix="/api/config")


def _ok(payload: object, status: int = 200):
    return jsonify(payload), status


def _handle_service_error(exc: Exception):
    if isinstance(exc, ValidationError):
        current_app.logger.warning("Config management validation error: %s", str(exc))
        return _ok({"error": str(exc)}, 400)
    if isinstance(exc, NotFoundError):
        current_app.logger.warning("Config management not found: %s", str(exc))
        return _ok({"error": str(exc)}, 404)
    if isinstance(exc, ConflictError):
        current_app.logger.warning("Config management conflict: %s", str(exc))
        return _ok({"error": str(exc)}, 409)
    if isinstance(exc, IntegrityError):
        current_app.logger.warning("Config management integrity error: %s", str(exc))
        return _ok({"error": "duplicate or invalid relation"}, 400)
    current_app.logger.exception("Unhandled config management error")
    raise exc


@config_management_bp.get("/issue-categories")
def list_issue_categories():
    return _ok(IssueCategoryService.list_items())


@config_management_bp.post("/issue-categories")
def create_issue_category():
    try:
        return _ok(IssueCategoryService.create(request.get_json(force=True)), 201)
    except Exception as exc:
        return _handle_service_error(exc)


@config_management_bp.put("/issue-categories/<int:item_id>")
def update_issue_category(item_id: int):
    try:
        return _ok(IssueCategoryService.update(item_id, request.get_json(force=True)))
    except Exception as exc:
        return _handle_service_error(exc)


@config_management_bp.delete("/issue-categories/<int:item_id>")
def delete_issue_category(item_id: int):
    try:
        IssueCategoryService.delete(item_id)
        return _ok({}, 204)
    except Exception as exc:
        return _handle_service_error(exc)


@config_management_bp.get("/severity-levels")
def list_severity_levels():
    return _ok(SeverityLevelService.list_items())


@config_management_bp.post("/severity-levels")
def create_severity_level():
    try:
        return _ok(SeverityLevelService.create(request.get_json(force=True)), 201)
    except Exception as exc:
        return _handle_service_error(exc)


@config_management_bp.put("/severity-levels/<int:item_id>")
def update_severity_level(item_id: int):
    try:
        return _ok(SeverityLevelService.update(item_id, request.get_json(force=True)))
    except Exception as exc:
        return _handle_service_error(exc)


@config_management_bp.delete("/severity-levels/<int:item_id>")
def delete_severity_level(item_id: int):
    try:
        SeverityLevelService.delete(item_id)
        return _ok({}, 204)
    except Exception as exc:
        return _handle_service_error(exc)


@config_management_bp.get("/rules")
def list_rules():
    query = request.args.get("query", "")
    tag = request.args.get("tag", "")
    return _ok(RuleService.list_items(query=query, tag=tag))


@config_management_bp.post("/rules")
def create_rule():
    try:
        return _ok(RuleService.create(request.get_json(force=True)), 201)
    except Exception as exc:
        return _handle_service_error(exc)


@config_management_bp.put("/rules/<int:item_id>")
def update_rule(item_id: int):
    try:
        return _ok(RuleService.update(item_id, request.get_json(force=True)))
    except Exception as exc:
        return _handle_service_error(exc)


@config_management_bp.delete("/rules/<int:item_id>")
def delete_rule(item_id: int):
    try:
        RuleService.delete(item_id)
        return _ok({}, 204)
    except Exception as exc:
        return _handle_service_error(exc)


@config_management_bp.get("/other/ignorefiles")
def get_ignorefiles():
    return _ok(OtherConfigService.get_ignorefiles())


@config_management_bp.put("/other/ignorefiles")
def update_ignorefiles():
    try:
        return _ok(OtherConfigService.update_ignorefiles(request.get_json(force=True)))
    except Exception as exc:
        return _handle_service_error(exc)


@config_management_bp.get("/dictionaries/colors")
def list_color_dictionary():
    return _ok(DictionaryService.list_colors())
