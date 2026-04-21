from __future__ import annotations

from datetime import datetime

from code_review_platform.app import create_app
from code_review_platform.extensions import db
from code_review_platform.modules.config_management.models import IssueCategory, SeverityLevel
from code_review_platform.modules.project_management.models import Project
from code_review_platform.modules.review_system.models import PullRequest, ReviewIssue, ReviewTask
from code_review_platform.modules.admin_overview.service import DailySummaryJob, DailySummaryService


def _create_test_app():
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_URL": "mysql+pymysql://u:p@127.0.0.1:3306/db",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SQLALCHEMY_ENGINE_OPTIONS": {},
            "REVIEW_MODEL_BASE_URL": "https://example.invalid/v1",
            "REVIEW_MODEL_API_KEY": "test-key",
            "REVIEW_MODEL_NAME": "gpt-test",
        }
    )
    with app.app_context():
        db.create_all()
    return app


def _seed_taxonomy(app):
    with app.app_context():
        c1 = IssueCategory(name="可维护性", prompt="p1", color="#FF8A65")
        c2 = IssueCategory(name="稳定性", prompt="p2", color="#4FC3F7")
        s1 = SeverityLevel(name="严重", prompt="s1", color="#EF5350")
        s2 = SeverityLevel(name="提示", prompt="s2", color="#66BB6A")
        db.session.add_all([c1, c2, s1, s2])
        db.session.commit()
        return c1.id, c2.id, s1.id, s2.id


def _seed_issue(
    app,
    *,
    created_at: datetime,
    category_id: int,
    severity_id: int,
    description: str = "desc",
    project_name: str | None = None,
):
    with app.app_context():
        normalized_project_name = project_name or f"项目-{created_at.timestamp()}-{category_id}-{severity_id}"
        project = Project.query.filter_by(name=normalized_project_name).first()
        if project is None:
            project = Project(
                name=normalized_project_name,
                description="",
                repo_url=(
                    f"https://gitlab.com/demo/{normalized_project_name}-{created_at.timestamp()}-"
                    f"{category_id}-{severity_id}"
                ),
                target_branches="",
                file_exclude_patterns="",
                repo_provider="GITLAB",
            )
            db.session.add(project)
            db.session.flush()

        pr = PullRequest(
            project_id=project.id,
            source_type="gitlab",
            repo_external_id="100",
            pr_external_id=f"pr-{created_at.timestamp()}-{category_id}-{severity_id}",
            pr_iid=f"{created_at.timestamp()}-{category_id}-{severity_id}",
            title="feat: test",
            web_url="https://gitlab.com/demo/repo/-/merge_requests/1",
            author_username="alice",
            status="OPEN",
            connector_payload_json={"description": "test"},
            created_at=created_at,
            updated_at=created_at,
        )
        db.session.add(pr)
        db.session.flush()

        task = ReviewTask(
            pr_id=pr.id,
            status="SUCCESS",
            payload_json={},
            idempotency_key=f"task-{created_at.timestamp()}-{category_id}-{severity_id}",
            created_at=created_at,
            updated_at=created_at,
        )
        db.session.add(task)
        db.session.flush()

        issue = ReviewIssue(
            task_id=task.id,
            pr_id=pr.id,
            filename="backend/src/demo.py",
            start_line=1,
            end_line=2,
            category_id=category_id,
            severity_id=severity_id,
            description=description,
            suggestion="fix",
            source_slice_index=0,
            created_at=created_at,
            updated_at=created_at,
        )
        db.session.add(issue)
        db.session.commit()
        return issue.id


def test_metrics_endpoint_returns_realtime_aggregates_for_given_date():
    app = _create_test_app()
    client = app.test_client()
    c1, c2, s1, s2 = _seed_taxonomy(app)

    _seed_issue(
        app,
        created_at=datetime(2026, 4, 17, 2, 30, 0),
        category_id=c1,
        severity_id=s1,
        description="a",
        project_name="平台后端",
    )
    _seed_issue(
        app,
        created_at=datetime(2026, 4, 17, 3, 15, 0),
        category_id=c1,
        severity_id=s2,
        description="b",
        project_name="平台后端",
    )
    _seed_issue(
        app,
        created_at=datetime(2026, 4, 17, 4, 0, 0),
        category_id=c2,
        severity_id=s1,
        description="c",
        project_name="平台前端",
    )
    _seed_issue(app, created_at=datetime(2026, 4, 16, 13, 0, 0), category_id=c2, severity_id=s2, description="old")

    resp = client.get("/api/admin/overview/metrics?date=2026-04-17&view=day")

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["view"] == "day"
    assert body["date"] == "2026-04-17"
    assert body["rangeStartDate"] == "2026-04-17"
    assert body["rangeEndDate"] == "2026-04-17"
    assert body["totalIssues"] == 3
    assert body["totalIssuesToday"] == 3
    assert body["lastEventAt"] == "2026-04-17T04:00:00Z"

    severity_map = {item["id"]: item for item in body["bySeverity"]}
    assert severity_map[s1]["count"] == 2
    assert severity_map[s2]["count"] == 1

    category_map = {item["id"]: item for item in body["byCategory"]}
    assert category_map[c1]["count"] == 2
    assert category_map[c2]["count"] == 1

    assert body["byProject"][0]["projectName"] == "平台后端"
    assert body["byProject"][0]["count"] == 2
    assert body["byProject"][1]["projectName"] == "平台前端"
    assert body["byProject"][1]["count"] == 1

    assert body["byProjectPrCount"][0]["projectName"] == "平台后端"
    assert body["byProjectPrCount"][0]["count"] == 2
    assert body["byProjectPrCount"][1]["projectName"] == "平台前端"
    assert body["byProjectPrCount"][1]["count"] == 1


def test_metrics_endpoint_supports_week_and_month_view():
    app = _create_test_app()
    client = app.test_client()
    c1, _c2, s1, _s2 = _seed_taxonomy(app)

    _seed_issue(
        app,
        created_at=datetime(2026, 4, 14, 2, 30, 0),
        category_id=c1,
        severity_id=s1,
        project_name="周内项目",
    )
    _seed_issue(
        app,
        created_at=datetime(2026, 4, 18, 2, 30, 0),
        category_id=c1,
        severity_id=s1,
        project_name="周内项目",
    )
    _seed_issue(
        app,
        created_at=datetime(2026, 3, 29, 2, 30, 0),
        category_id=c1,
        severity_id=s1,
        project_name="月外项目",
    )

    week_resp = client.get("/api/admin/overview/metrics?date=2026-04-17&view=week")
    assert week_resp.status_code == 200
    week_body = week_resp.get_json()
    assert week_body["view"] == "week"
    assert week_body["rangeStartDate"] == "2026-04-13"
    assert week_body["rangeEndDate"] == "2026-04-19"
    assert week_body["totalIssues"] == 2

    month_resp = client.get("/api/admin/overview/metrics?date=2026-04-17&view=month")
    assert month_resp.status_code == 200
    month_body = month_resp.get_json()
    assert month_body["view"] == "month"
    assert month_body["rangeStartDate"] == "2026-04-01"
    assert month_body["rangeEndDate"] == "2026-04-30"
    assert month_body["totalIssues"] == 2


def test_daily_summary_endpoint_returns_empty_state_when_no_materialized_row():
    app = _create_test_app()
    client = app.test_client()

    resp = client.get("/api/admin/overview/daily-summary?date=2026-04-17")

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["date"] == "2026-04-17"
    assert body["summaryMarkdown"] == ""
    assert body["sourceIssueCount"] == 0
    assert body["lastGeneratedAt"] is None
    assert body["status"] == "skipped"


def test_daily_summary_job_skips_without_increment_and_generates_when_new_issues(monkeypatch):
    app = _create_test_app()
    c1, _c2, s1, _s2 = _seed_taxonomy(app)

    calls = {"count": 0}

    class _Resp:
        def __init__(self, content: str):
            self.content = content

    class _FakeModel:
        def invoke(self, _prompt):
            calls["count"] += 1
            return _Resp("# 今日总结\n- 新增风险点 1 条")

    with app.app_context():
        from code_review_platform.modules.review_system import llm_factory

        monkeypatch.setattr(llm_factory.ReviewModelFactory, "create_chat_model", lambda _settings: _FakeModel())

        job = DailySummaryJob()

        first = job.run_once(now=datetime(2026, 4, 17, 10, 0, 0))
        assert first["status"] == "SKIPPED_NO_INCREMENT"
        assert calls["count"] == 0

        _seed_issue(app, created_at=datetime(2026, 4, 17, 2, 30, 0), category_id=c1, severity_id=s1)
        second = job.run_once(now=datetime(2026, 4, 17, 11, 0, 0))
        assert second["status"] == "READY"
        assert calls["count"] == 1

        summary = DailySummaryService.get_daily_summary("2026-04-17")
        assert summary["status"] == "ready"
        assert "今日总结" in summary["summaryMarkdown"]
        assert summary["sourceIssueCount"] == 1

        third = job.run_once(now=datetime(2026, 4, 17, 12, 0, 0))
        assert third["status"] == "SKIPPED_NO_INCREMENT"
        assert calls["count"] == 1


def test_daily_summary_job_does_not_run_outside_schedule_window():
    app = _create_test_app()

    with app.app_context():
        job = DailySummaryJob()

        before_window = job.run_once(now=datetime(2026, 4, 17, 9, 59, 0))
        assert before_window["status"] == "SKIPPED_WINDOW"

        weekend = job.run_once(now=datetime(2026, 4, 18, 10, 0, 0))
        assert weekend["status"] == "SKIPPED_WINDOW"
