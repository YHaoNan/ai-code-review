from __future__ import annotations

import logging

from flask import Blueprint, jsonify, request

from .service import ConnectorError, GitLabWebhookService

logger = logging.getLogger(__name__)

gitlab_connector_bp = Blueprint(
    "gitlab_connector", __name__, url_prefix="/api/connectors/gitlab"
)


def _ok(payload: object, status: int = 200):
    return jsonify(payload), status


@gitlab_connector_bp.post("/webhook")
def receive_webhook():
    logger.info("gitlab webhook http request started")
    try:
        payload = request.get_json(silent=True)
        result = GitLabWebhookService.handle_webhook(
            headers=dict(request.headers),
            payload=payload,
            raw_body=request.get_data(as_text=True),
        )
        logger.info("gitlab webhook http request completed", extra={"status": result.get("status")})
        return _ok(result, 200)
    except ConnectorError as exc:
        logger.warning(
            "gitlab connector handled error",
            extra={"code": exc.code, "error_message": exc.message, "status_code": exc.status_code},
        )
        return _ok({"code": exc.code, "message": exc.message}, exc.status_code)
    except Exception:
        logger.exception("unhandled gitlab webhook error")
        return _ok({"code": "INTERNAL_ERROR", "message": "服务端异常"}, 500)
