from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from .service import (
    BadRequestError,
    NotFoundError,
    ProjectIssueService,
    ProjectMetaService,
    ProjectPrService,
    ProjectService,
    ServiceError,
    parse_optional_int,
    parse_pagination_params,
    parse_review_status,
    parse_tag_ids,
)

project_management_bp = Blueprint("project_management", __name__, url_prefix="/api/projects")


def _ok(payload: object, status: int = 200):
    return jsonify(payload), status


def _error_payload(code: str, message: str, details: dict | None = None):
    return {"code": code, "message": message, "details": details or {}}


def _handle_service_error(exc: Exception):
    if isinstance(exc, ServiceError):
        current_app.logger.warning(
            "Project management service error: %s (%s)",
            exc.message,
            exc.code,
            extra={"details": exc.details or {}},
        )
        return _ok(_error_payload(exc.code, exc.message, exc.details), exc.status_code)
    current_app.logger.exception("Unhandled project management error")
    return _ok(_error_payload("INTERNAL_ERROR", "服务端异常"), 500)


@project_management_bp.get("")
def list_projects():
    try:
        page, page_size = parse_pagination_params(
            request.args.get("page"), request.args.get("pageSize")
        )
        payload = ProjectService.list_projects(
            page=page,
            page_size=page_size,
            name=request.args.get("name", ""),
            tag_ids=parse_tag_ids(request.args.get("tagIds")),
        )
        return _ok(payload)
    except Exception as exc:
        return _handle_service_error(exc)


@project_management_bp.post("")
def create_project():
    try:
        payload = request.get_json(force=True) or {}
        return _ok(ProjectService.create(payload), 201)
    except Exception as exc:
        return _handle_service_error(exc)


@project_management_bp.get("/<int:project_id>")
def get_project(project_id: int):
    try:
        return _ok(ProjectService.detail(project_id))
    except Exception as exc:
        return _handle_service_error(exc)


@project_management_bp.put("/<int:project_id>")
def update_project(project_id: int):
    try:
        payload = request.get_json(force=True) or {}
        return _ok(ProjectService.update(project_id, payload))
    except Exception as exc:
        return _handle_service_error(exc)


@project_management_bp.delete("/<int:project_id>")
def delete_project(project_id: int):
    try:
        ProjectService.soft_delete(project_id)
        return _ok({}, 204)
    except Exception as exc:
        return _handle_service_error(exc)


@project_management_bp.get("/<int:project_id>/prs")
def list_project_prs(project_id: int):
    try:
        page, page_size = parse_pagination_params(
            request.args.get("page"), request.args.get("pageSize")
        )
        return _ok(
            ProjectPrService.list_project_prs(
                project_id,
                page,
                page_size,
                status=parse_review_status(request.args.get("status")),
                keyword=str(request.args.get("keyword") or ""),
            )
        )
    except Exception as exc:
        return _handle_service_error(exc)


@project_management_bp.get("/<int:project_id>/issues")
def list_project_issues(project_id: int):
    try:
        page, page_size = parse_pagination_params(
            request.args.get("page"), request.args.get("pageSize")
        )
        return _ok(
            ProjectIssueService.list_project_issues(
                project_id,
                page,
                page_size,
                pr_id=parse_optional_int(request.args.get("prId"), "prId"),
                category_id=parse_optional_int(request.args.get("categoryId"), "categoryId"),
                severity_id=parse_optional_int(request.args.get("severityId"), "severityId"),
            )
        )
    except Exception as exc:
        return _handle_service_error(exc)


@project_management_bp.get("/meta/new-form-init")
def get_new_form_init():
    try:
        return _ok(ProjectMetaService.get_new_form_init())
    except Exception as exc:
        return _handle_service_error(exc)
