from __future__ import annotations

from code_review_platform.app import create_app
from code_review_platform.extensions import db
from code_review_platform.modules.config_management.models import RuleReference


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


def test_issue_category_prompt_length_validation():
    app = _create_test_app()
    client = app.test_client()

    response = client.post(
        "/api/config/issue-categories",
        json={"name": "安全", "prompt": "x" * 2001, "color": "#ff0000"},
    )

    assert response.status_code == 400
    assert "exceeds 2000" in response.get_json()["error"]


def test_issue_category_color_must_in_dictionary():
    app = _create_test_app()
    client = app.test_client()

    response = client.post(
        "/api/config/issue-categories",
        json={"name": "安全", "prompt": "ok", "color": "#123456"},
    )

    assert response.status_code == 400
    assert "allowed color dictionary" in response.get_json()["error"]


def test_color_dictionary_endpoint_returns_theme_colors():
    app = _create_test_app()
    client = app.test_client()

    response = client.get("/api/config/dictionaries/colors")

    assert response.status_code == 200
    payload = response.get_json()
    assert isinstance(payload, list)
    assert len(payload) > 0
    assert {"code", "label", "value"}.issubset(payload[0].keys())


def test_rule_cannot_delete_when_referenced():
    app = _create_test_app()
    client = app.test_client()

    create_resp = client.post(
        "/api/config/rules",
        json={
            "name": "后端规范",
            "summary": "desc",
            "exclude_file_patterns": ["^tests/"],
            "content": "rule content",
            "tags": ["backend"],
        },
    )
    rule_id = create_resp.get_json()["id"]

    with app.app_context():
        db.session.add(
            RuleReference(rule_id=rule_id, source_type="repo", source_id="repo-1")
        )
        db.session.commit()

    response = client.delete(f"/api/config/rules/{rule_id}")
    assert response.status_code == 409
    assert "referenced rule cannot be deleted" in response.get_json()["error"]


def test_rule_search_by_name_and_tag():
    app = _create_test_app()
    client = app.test_client()

    client.post(
        "/api/config/rules",
        json={
            "name": "Python-Style",
            "summary": "python backend style",
            "exclude_file_patterns": [],
            "content": "style",
            "tags": ["python", "backend"],
        },
    )
    client.post(
        "/api/config/rules",
        json={
            "name": "Frontend-Rule",
            "summary": "frontend quality",
            "exclude_file_patterns": [],
            "content": "fe",
            "tags": ["frontend"],
        },
    )

    by_name = client.get("/api/config/rules?query=python")
    assert by_name.status_code == 200
    assert len(by_name.get_json()) == 1
    assert by_name.get_json()[0]["name"] == "Python-Style"

    by_tag = client.get("/api/config/rules?tag=front")
    assert by_tag.status_code == 200
    assert len(by_tag.get_json()) == 1
    assert by_tag.get_json()[0]["name"] == "Frontend-Rule"
