from __future__ import annotations

from code_review_platform.app import create_app
from code_review_platform.extensions import db
from code_review_platform.modules.gitlab_connector.models import PullRequest, ReviewTask
from code_review_platform.modules.project_management.models import Project
from code_review_platform.modules.gitlab_connector.service import (
    GitLabConnector,
    GitLabReviewReporter,
    ReviewTaskExecutor,
    ReviewTaskService,
)


def _create_test_app():
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_URL": "mysql+pymysql://u:p@127.0.0.1:3306/db",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SQLALCHEMY_ENGINE_OPTIONS": {},
            "GITLAB_WEBHOOK_TOKEN": "test-webhook-token",
            "GITLAB_ACCESS_TOKEN": "test-access-token",
            "REVIEW_TASK_POLLING_ENABLED": False,
        }
    )
    with app.app_context():
        db.create_all()
    return app


def _valid_webhook_payload(action: str = "open") -> dict:
    return {
        "object_kind": "merge_request",
        "project": {
            "id": 123,
            "path_with_namespace": "demo/group-repo",
            "web_url": "https://gitlab.com/demo/group-repo",
        },
        "user": {"username": "alice"},
        "object_attributes": {
            "id": 2001,
            "iid": 12,
            "title": "fix: connector",
            "description": "desc",
            "url": "https://gitlab.com/demo/group-repo/-/merge_requests/12",
            "action": action,
            "source_branch": "feature/x",
            "target_branch": "main",
            "last_commit": {"id": "abcdef"},
            "diff_refs": {"base_sha": "a", "head_sha": "b", "start_sha": "c"},
        },
        "commits": [{"id": "abcdef"}],
        "changes": {"changes": [{"new_path": "a.py"}]},
    }


def _webhook_headers(token: str = "test-webhook-token") -> dict[str, str]:
    return {
        "X-Gitlab-Event": "Merge Request Hook",
        "X-Gitlab-Token": token,
    }


def test_gitlab_webhook_accepts_supported_event_and_persists_task():
    app = _create_test_app()
    client = app.test_client()
    with app.app_context():
        db.session.add(
            Project(
                name="demo-project",
                description="",
                repo_url="https://gitlab.com/demo/group-repo",
                repo_provider="GITLAB",
            )
        )
        db.session.commit()

    response = client.post(
        "/api/connectors/gitlab/webhook",
        json=_valid_webhook_payload(),
        headers=_webhook_headers(),
    )

    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "accepted"
    assert body["intakeMs"] < 5000

    with app.app_context():
        assert PullRequest.query.count() == 1
        assert ReviewTask.query.count() == 1
        pr = PullRequest.query.first()
        assert pr is not None
        assert pr.project_id is not None
        task = ReviewTask.query.first()
        assert task is not None
        assert task.status == "WAITING"


def test_gitlab_webhook_rejects_invalid_token():
    app = _create_test_app()
    client = app.test_client()

    response = client.post(
        "/api/connectors/gitlab/webhook",
        json=_valid_webhook_payload(),
        headers=_webhook_headers(token="bad-token"),
    )

    assert response.status_code == 401
    assert response.get_json()["code"] == "UNAUTHORIZED"

    with app.app_context():
        assert PullRequest.query.count() == 0
        assert ReviewTask.query.count() == 0


def test_gitlab_webhook_returns_400_for_invalid_payload():
    app = _create_test_app()
    client = app.test_client()

    response = client.post(
        "/api/connectors/gitlab/webhook",
        json={"object_kind": "push"},
        headers=_webhook_headers(),
    )

    assert response.status_code == 400
    assert response.get_json()["code"] == "BAD_REQUEST"


def test_gitlab_webhook_ignores_unsupported_action_without_side_effects():
    app = _create_test_app()
    client = app.test_client()

    response = client.post(
        "/api/connectors/gitlab/webhook",
        json=_valid_webhook_payload(action="merge"),
        headers=_webhook_headers(),
    )

    assert response.status_code == 200
    assert response.get_json()["status"] == "ignored"

    with app.app_context():
        assert ReviewTask.query.count() == 0


def test_gitlab_webhook_is_idempotent_for_replayed_event():
    app = _create_test_app()
    client = app.test_client()
    with app.app_context():
        db.session.add(
            Project(
                name="demo-project",
                description="",
                repo_url="https://gitlab.com/demo/group-repo",
                repo_provider="GITLAB",
            )
        )
        db.session.commit()
    payload = _valid_webhook_payload()

    first = client.post(
        "/api/connectors/gitlab/webhook",
        json=payload,
        headers=_webhook_headers(),
    )
    second = client.post(
        "/api/connectors/gitlab/webhook",
        json=payload,
        headers=_webhook_headers(),
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.get_json()["taskCreated"] is True
    assert second.get_json()["taskCreated"] is False

    with app.app_context():
        assert PullRequest.query.count() == 1
        assert ReviewTask.query.count() == 1


def test_claim_next_waiting_task_is_single_winner():
    app = _create_test_app()
    with app.app_context():
        pr = PullRequest(
            source_type="gitlab",
            repo_external_id="123",
            pr_external_id="2001",
            pr_iid="12",
            title="fix: connector",
            web_url="https://gitlab.com/demo/group-repo/-/merge_requests/12",
            author_username="alice",
            status="OPEN",
            connector_payload_json={"schema_version": 1},
        )
        db.session.add(pr)
        db.session.flush()
        task = ReviewTask(
            pr_id=pr.id,
            status="WAITING",
            payload_json={"repo_external_id": "123", "pr_iid": "12", "title": "x"},
            idempotency_key="k1",
        )
        db.session.add(task)
        db.session.commit()

        winner = ReviewTaskService.claim_next_waiting_task()
        loser = ReviewTaskService.claim_next_waiting_task()

        assert winner is not None
        assert winner.status == "RUNNING"
        assert loser is None


def test_reporter_retries_and_marks_success(monkeypatch):
    app = _create_test_app()
    attempts = {"count": 0}

    with app.app_context():
        pr = PullRequest(
            source_type="gitlab",
            repo_external_id="123",
            pr_external_id="2001",
            pr_iid="12",
            title="fix: connector",
            web_url="https://gitlab.com/demo/group-repo/-/merge_requests/12",
            author_username="alice",
            status="OPEN",
            connector_payload_json={"schema_version": 1},
        )
        db.session.add(pr)
        db.session.flush()
        task = ReviewTask(
            pr_id=pr.id,
            status="RUNNING",
            payload_json={"repo_external_id": "123", "pr_iid": "12", "title": "fix: connector"},
            idempotency_key="k2",
        )
        db.session.add(task)
        db.session.commit()

        reporter = GitLabReviewReporter(
            api_base_url="https://gitlab.example/api/v4", access_token="token"
        )

        def flaky_post(*_args, **_kwargs):
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise TimeoutError("temporary timeout")
            return {"id": 1}

        monkeypatch.setattr(reporter, "_post_note", flaky_post)

        executor = ReviewTaskExecutor(reporter=reporter, max_report_retries=3)
        executor.execute_task(task)

        db.session.refresh(task)
        assert attempts["count"] == 3
        assert task.status == "SUCCESS"
        assert task.reported_at is not None
        assert task.result_markdown


def test_reporter_dedupes_visible_comment_for_same_task(monkeypatch):
    app = _create_test_app()
    calls = {"count": 0}

    with app.app_context():
        pr = PullRequest(
            source_type="gitlab",
            repo_external_id="123",
            pr_external_id="2001",
            pr_iid="12",
            title="fix: connector",
            web_url="https://gitlab.com/demo/group-repo/-/merge_requests/12",
            author_username="alice",
            status="OPEN",
            connector_payload_json={"schema_version": 1},
        )
        db.session.add(pr)
        db.session.flush()
        task = ReviewTask(
            pr_id=pr.id,
            status="RUNNING",
            payload_json={"repo_external_id": "123", "pr_iid": "12", "title": "fix: connector"},
            idempotency_key="k3",
            result_markdown="mock",
        )
        db.session.add(task)
        db.session.commit()

        reporter = GitLabReviewReporter(
            api_base_url="https://gitlab.example/api/v4", access_token="token"
        )

        def fake_post(*_args, **_kwargs):
            calls["count"] += 1
            return {"id": calls["count"]}

        monkeypatch.setattr(reporter, "_post_note", fake_post)

        reporter.report_review_result(task)
        db.session.refresh(task)
        assert calls["count"] == 1

        reporter.report_review_result(task)
        assert calls["count"] == 1


def test_gitlab_connector_report_review_result_interpolates_summary_and_issue_count(monkeypatch):
    app = _create_test_app()

    with app.app_context():
        pr = PullRequest(
            source_type="gitlab",
            repo_external_id="123",
            pr_external_id="2001",
            pr_iid="12",
            title="fix: connector",
            web_url="https://gitlab.com/demo/group-repo/-/merge_requests/12",
            author_username="alice",
            status="OPEN",
            connector_payload_json={"schema_version": 1},
        )
        db.session.add(pr)
        db.session.commit()

        connector = GitLabConnector(
            api_base_url="https://gitlab.example/api/v4",
            access_token="token",
        )

        captured: dict[str, object] = {}

        def fake_request_json(_method: str, _endpoint: str, payload: dict | None = None):
            captured["payload"] = payload
            return {"id": 999}

        monkeypatch.setattr(connector, "_request_json", fake_request_json)

        result = connector.report_review_result(
            pr_id=pr.id,
            task_id=2,
            summary_markdown="## Summary\\nDone",
            issues=[{"id": 1}, {"id": 2}],
        )

        assert result["external_comment_id"] == "999"
        payload = captured.get("payload")
        assert isinstance(payload, dict)
        body = str(payload.get("body") or "")
        assert "{summary_markdown}" not in body
        assert "{len(issues)}" not in body
        assert "## Summary" in body
        assert "Structured issues: 2" in body
