from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from .service import BadRequestError, ConnectorError, GitLabWebhookService

gitlab_connector_bp = Blueprint(
    "gitlab_connector", __name__, url_prefix="/api/connectors/gitlab"
)


def _ok(payload: object, status: int = 200):
    return jsonify(payload), status


@gitlab_connector_bp.post("/webhook")
def receive_webhook():
    try:
        payload = request.get_json(silent=True)
        result = GitLabWebhookService.handle_webhook(
            headers=dict(request.headers),
            payload=payload,
            raw_body=request.get_data(as_text=True),
        )
        return _ok(result, 200)
    except ConnectorError as exc:
        current_app.logger.warning("GitLab connector error: %s", exc.message)
        return _ok({"code": exc.code, "message": exc.message}, exc.status_code)
    except BadRequestError as exc:
        current_app.logger.warning("GitLab connector bad request: %s", exc.message)
        return _ok({"code": exc.code, "message": exc.message}, exc.status_code)
    except Exception:
        current_app.logger.exception("Unhandled gitlab webhook error")
        return _ok({"code": "INTERNAL_ERROR", "message": "服务端异常"}, 500)