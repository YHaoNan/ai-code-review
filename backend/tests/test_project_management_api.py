from __future__ import annotations

from datetime import datetime, timedelta

from code_review_platform.app import create_app
from code_review_platform.extensions import db
from code_review_platform.modules.config_management.models import IssueCategory, Rule, SeverityLevel
from code_review_platform.modules.project_management.models import Project, ProjectPR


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


def _seed_global_config(app):
    with app.app_context():
        issue = IssueCategory(name="可维护性", prompt="默认分类提示", color="#FF8A65")
        severity = SeverityLevel(name="严重", prompt="默认严重程度提示", color="#3EA9F5")
        rule = Rule(
            name="后端规范",
            summary="desc",
            exclude_file_patterns=[],
            content="rule content",
        )
        db.session.add_all([issue, severity, rule])
        db.session.commit()
        return issue.id, severity.id, rule.id


def _project_payload(issue_id: int, severity_id: int, rule_id: int, *, name: str = "平台后端", repo: str = "https://gitlab.com/a/b"):
    return {
        "name": name,
        "description": "项目描述",
        "repoUrl": repo,
        "tagNames": ["后端", "核心"],
        "ruleIds": [rule_id],
        "issueCategoryPrompts": [{"issueCategoryId": issue_id, "prompt": "项目分类提示"}],
        "severityLevelPrompts": [{"severityLevelId": severity_id, "prompt": "项目严重程度提示"}],
    }


def test_create_project_and_get_detail():
    app = _create_test_app()
    client = app.test_client()
    issue_id, severity_id, rule_id = _seed_global_config(app)

    create_resp = client.post(
        "/api/projects",
        json=_project_payload(issue_id, severity_id, rule_id),
    )

    assert create_resp.status_code == 201
    body = create_resp.get_json()
    assert body["name"] == "平台后端"
    assert body["repoProvider"] == "GITLAB"
    assert len(body["tags"]) == 2
    assert body["issueCategoryPrompts"][0]["issueCategoryId"] == issue_id

    detail_resp = client.get(f"/api/projects/{body['id']}")
    assert detail_resp.status_code == 200
    assert detail_resp.get_json()["name"] == "平台后端"


def test_project_name_and_repo_conflict_returns_409():
    app = _create_test_app()
    client = app.test_client()
    issue_id, severity_id, rule_id = _seed_global_config(app)

    payload = _project_payload(issue_id, severity_id, rule_id)
    assert client.post("/api/projects", json=payload).status_code == 201

    by_name = client.post(
        "/api/projects",
        json=_project_payload(issue_id, severity_id, rule_id, repo="https://gitlab.com/a/c"),
    )
    assert by_name.status_code == 409
    assert by_name.get_json()["code"] == "PROJECT_NAME_CONFLICT"

    by_repo = client.post(
        "/api/projects",
        json=_project_payload(issue_id, severity_id, rule_id, name="平台前端"),
    )
    assert by_repo.status_code == 409
    assert by_repo.get_json()["code"] == "PROJECT_REPO_URL_CONFLICT"


def test_list_projects_with_name_and_tag_and_filter():
    app = _create_test_app()
    client = app.test_client()
    issue_id, severity_id, rule_id = _seed_global_config(app)

    client.post(
        "/api/projects",
        json=_project_payload(issue_id, severity_id, rule_id, name="平台后端", repo="https://gitlab.com/a/backend"),
    )
    client.post(
        "/api/projects",
        json={
            **_project_payload(issue_id, severity_id, rule_id, name="平台前端", repo="https://gitlab.com/a/frontend"),
            "tagNames": ["前端", "核心"],
        },
    )

    all_resp = client.get("/api/projects?page=1&pageSize=20&name=平台")
    assert all_resp.status_code == 200
    all_body = all_resp.get_json()
    assert all_body["total"] == 2
    assert len(all_body["items"]) == 2

    first_tag_id = all_body["items"][0]["tags"][0]["id"]
    second_tag_id = all_body["items"][0]["tags"][1]["id"]
    and_resp = client.get(f"/api/projects?tagIds={first_tag_id},{second_tag_id}")
    assert and_resp.status_code == 200
    assert and_resp.get_json()["total"] == 1


def test_soft_delete_removes_project_from_default_query():
    app = _create_test_app()
    client = app.test_client()
    issue_id, severity_id, rule_id = _seed_global_config(app)

    create_resp = client.post("/api/projects", json=_project_payload(issue_id, severity_id, rule_id))
    project_id = create_resp.get_json()["id"]

    delete_resp = client.delete(f"/api/projects/{project_id}")
    assert delete_resp.status_code == 204

    list_resp = client.get("/api/projects")
    assert list_resp.status_code == 200
    assert list_resp.get_json()["total"] == 0


def test_new_form_init_and_pr_list():
    app = _create_test_app()
    client = app.test_client()
    issue_id, severity_id, rule_id = _seed_global_config(app)

    init_resp = client.get("/api/projects/meta/new-form-init")
    assert init_resp.status_code == 200
    init_body = init_resp.get_json()
    assert init_body["issueCategories"][0]["issueCategoryId"] == issue_id
    assert init_body["severityLevels"][0]["severityLevelId"] == severity_id

    create_resp = client.post("/api/projects", json=_project_payload(issue_id, severity_id, rule_id))
    project_id = create_resp.get_json()["id"]

    with app.app_context():
        now = datetime.utcnow()
        db.session.add_all(
            [
                ProjectPR(
                    project_id=project_id,
                    external_pr_id="12",
                    title="fix: A",
                    description="desc A",
                    status="FINISHED",
                    url="https://gitlab.com/a/b/-/merge_requests/12",
                    updated_at=now - timedelta(minutes=1),
                ),
                ProjectPR(
                    project_id=project_id,
                    external_pr_id="13",
                    title="fix: B",
                    description="desc B",
                    status="FINISHED",
                    url="https://gitlab.com/a/b/-/merge_requests/13",
                    updated_at=now,
                ),
            ]
        )
        db.session.commit()

    prs_resp = client.get(f"/api/projects/{project_id}/prs?page=1&pageSize=20")
    assert prs_resp.status_code == 200
    prs_body = prs_resp.get_json()
    assert prs_body["total"] == 2
    assert prs_body["items"][0]["externalPrId"] == "13"


def test_update_project_replaces_relations_and_validates_prompt():
    app = _create_test_app()
    client = app.test_client()
    issue_id, severity_id, rule_id = _seed_global_config(app)

    create_resp = client.post("/api/projects", json=_project_payload(issue_id, severity_id, rule_id))
    body = create_resp.get_json()

    update_payload = {
        **_project_payload(issue_id, severity_id, rule_id, name="平台后端-v2", repo="https://gitlab.com/a/b-v2"),
        "tagNames": ["服务端"],
        "issueCategoryPrompts": [{"issueCategoryId": issue_id, "prompt": "更新后的提示词"}],
    }
    update_resp = client.put(f"/api/projects/{body['id']}", json=update_payload)
    assert update_resp.status_code == 200
    updated = update_resp.get_json()
    assert updated["name"] == "平台后端-v2"
    assert len(updated["tags"]) == 1
    assert updated["issueCategoryPrompts"][0]["prompt"] == "更新后的提示词"

    invalid_resp = client.put(
        f"/api/projects/{body['id']}",
        json={
            **update_payload,
            "issueCategoryPrompts": [{"issueCategoryId": issue_id, "prompt": "x" * 2001}],
        },
    )
    assert invalid_resp.status_code == 422
    assert invalid_resp.get_json()["code"] == "VALIDATION_ERROR"
