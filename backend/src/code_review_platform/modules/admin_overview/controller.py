from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from .service import DailySummaryService, OverviewMetricsService, ServiceError

admin_overview_bp = Blueprint("admin_overview", __name__, url_prefix="/api/admin/overview")


def _ok(payload: object, status: int = 200):
    return jsonify(payload), status


def _handle_service_error(exc: Exception):
    if isinstance(exc, ServiceError):
        current_app.logger.warning(
            "admin overview service error: %s (%s)",
            exc.message,
            exc.code,
            extra={"details": exc.details or {}},
        )
        return _ok({"code": exc.code, "message": exc.message, "details": exc.details or {}}, exc.status_code)
    current_app.logger.exception("Unhandled admin overview error")
    return _ok({"code": "INTERNAL_ERROR", "message": "服务端异常", "details": {}}, 500)


@admin_overview_bp.get("/metrics")
def get_overview_metrics():
    try:
        return _ok(
            OverviewMetricsService.get_metrics(
                request.args.get("date"),
                request.args.get("view"),
            )
        )
    except Exception as exc:  # noqa: BLE001
        return _handle_service_error(exc)


@admin_overview_bp.get("/daily-summary")
def get_daily_summary():
    try:
        return _ok(DailySummaryService.get_daily_summary(request.args.get("date")))
    except Exception as exc:  # noqa: BLE001
        return _handle_service_error(exc)
