from code_review_platform import app as app_module
from code_review_platform.app import create_app
from code_review_platform.extensions import db


def _create_test_app():
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_URL": "mysql+pymysql://u:p@127.0.0.1:3306/db",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SQLALCHEMY_ENGINE_OPTIONS": {},
        }
    )
    with app.app_context():
        db.create_all()
    return app


def test_health_endpoint_returns_service_and_database_status(monkeypatch):
    monkeypatch.setattr(app_module, "probe_database", lambda: {"ok": True, "status": "up"})
    app = _create_test_app()
    client = app.test_client()

    response = client.get("/api/health")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["service"] == "ok"
    assert payload["database"]["status"] == "up"
    assert payload["database"]["ok"] is True


def test_health_endpoint_returns_503_when_database_is_unavailable(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "probe_database",
        lambda: {"ok": False, "status": "down", "error": "connect error"},
    )
    app = _create_test_app()
    client = app.test_client()

    response = client.get("/api/health")

    assert response.status_code == 503
    payload = response.get_json()
    assert payload["database"]["status"] == "down"
    assert payload["database"]["ok"] is False
