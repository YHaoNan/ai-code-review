from __future__ import annotations

from flask import Flask, jsonify

from .config import load_settings
from .database import probe_database
from .extensions import db, migrate
from .logging_setup import configure_logging
from .modules.admin_overview import admin_overview_bp
from .modules.admin_overview import models as _admin_overview_models  # noqa: F401
from .modules.admin_overview.scheduler import start_daily_summary_if_enabled
from .modules.config_management import config_management_bp
from .modules.config_management import models as _config_models  # noqa: F401
from .modules.gitlab_connector import gitlab_connector_bp
from .modules.gitlab_connector.service import GitLabConnector
from .modules.project_management import project_management_bp
from .modules.project_management import models as _project_models  # noqa: F401
from .modules.review_system import models as _review_models  # noqa: F401
from .modules.review_system.contracts import ConnectorRegistry
from .modules.review_system.executor import start_polling_if_enabled
from .modules.review_system.git_utils import check_git_available


def create_app(config_overrides: dict[str, object] | None = None) -> Flask:
    git_ok, git_message = check_git_available()
    if not git_ok:
        raise RuntimeError(f"Git check failed: {git_message}")

    app = Flask(__name__)
    settings = load_settings(config_overrides)
    configure_logging(settings)
    app.config.update(settings)

    app.logger.info(
        "application bootstrapping",
        extra={
            "app_env": app.config.get("APP_ENV"),
            "app_host": app.config.get("APP_HOST"),
            "app_port": app.config.get("APP_PORT"),
        },
    )

    db.init_app(app)
    migrate.init_app(app, db)
    app.register_blueprint(admin_overview_bp)
    app.register_blueprint(config_management_bp)
    app.register_blueprint(gitlab_connector_bp)
    app.register_blueprint(project_management_bp)
    ConnectorRegistry.register(
        "gitlab",
        lambda: GitLabConnector(
            api_base_url=str(app.config.get("GITLAB_API_BASE_URL", "https://gitlab.com/api/v4")),
            access_token=str(app.config.get("GITLAB_ACCESS_TOKEN", "")),
        ),
    )
    start_polling_if_enabled(app)
    start_daily_summary_if_enabled(app)

    @app.get("/api/health")
    def health() -> tuple[object, int]:
        db_result = probe_database()
        status_code = 200 if db_result["ok"] else 503
        return (
            jsonify(
                {
                    "service": "ok",
                    "environment": app.config["APP_ENV"],
                    "database": db_result,
                }
            ),
            status_code,
        )

    app.logger.info("application started")
    return app
