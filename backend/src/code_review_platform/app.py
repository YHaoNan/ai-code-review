from __future__ import annotations

from flask import Flask, jsonify

from .config import load_settings
from .database import probe_database
from .extensions import db, migrate
from .modules.config_management import config_management_bp
from .modules.config_management import models as _config_models  # noqa: F401
from .modules.gitlab_connector import gitlab_connector_bp
from .modules.gitlab_connector import models as _gitlab_models  # noqa: F401
from .modules.gitlab_connector.executor import start_polling_if_enabled
from .modules.project_management import project_management_bp
from .modules.project_management import models as _project_models  # noqa: F401


def create_app(config_overrides: dict[str, object] | None = None) -> Flask:
    app = Flask(__name__)
    settings = load_settings(config_overrides)
    app.config.update(settings)
    db.init_app(app)
    migrate.init_app(app, db)
    app.register_blueprint(config_management_bp)
    app.register_blueprint(gitlab_connector_bp)
    app.register_blueprint(project_management_bp)
    start_polling_if_enabled(app)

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

    return app
