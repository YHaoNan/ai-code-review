from __future__ import annotations

from code_review_platform.app import create_app
from code_review_platform.extensions import db
from code_review_platform.modules.config_management.models import IssueCategory, SeverityLevel
from code_review_platform.modules.gitlab_connector.models import PullRequest, ReviewIssue, ReviewTask
from code_review_platform.modules.gitlab_connector.service import (
    ConnectorRegistry,
    ReviewTaskExecutor,
    ReviewTaskService,
)
from code_review_platform.modules.review_system import llm_factory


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
            "MAX_FILE_ISSUE": 2,
            "MAX_PR_ISSUE": 3,
            "MAX_FILE_SLICE": 2,
            "MODEL_CONTEXT_SAFE_RATIO": 0.8,
            "MAX_CONCURRENT_JOB": 2,
            "MAX_CONCURRENT_REVIEW": 2,
            "REVIEW_MODEL_NAME": "gpt-test",
            "REVIEW_MODEL_API_KEY": "test-key",
            "REVIEW_MODEL_BASE_URL": "https://example.invalid/v1",
            "REVIEW_MODEL_MAX_CONTEXT_TOKENS": 200,
        }
    )
    with app.app_context():
        db.create_all()
    return app


def _insert_waiting_task() -> int:
    pr = PullRequest(
        source_type="gitlab",
        repo_external_id="123",
        pr_external_id="2001",
        pr_iid="12",
        title="feat: review",
        web_url="https://gitlab.example/pr/12",
        author_username="alice",
        status="OPEN",
        connector_payload_json={"schema_version": 1},
        head_branch="feature/x",
        base_branch="main",
        head_sha="abc123def456",
    )
    db.session.add(pr)
    db.session.flush()

    task = ReviewTask(
        pr_id=pr.id,
        status="WAITING",
        payload_json={"source_type": "gitlab", "repo_external_id": "123", "pr_iid": "12"},
        idempotency_key="k-pipeline",
    )
    db.session.add(task)
    db.session.commit()
    return task.id


def _seed_taxonomy() -> None:
    db.session.add(IssueCategory(name="性能", prompt="性能问题", color="#111111"))
    db.session.add(IssueCategory(name="稳定性", prompt="稳定性问题", color="#222222"))
    db.session.add(SeverityLevel(name="致命", prompt="必须修复", color="#333333"))
    db.session.add(SeverityLevel(name="严重", prompt="优先修复", color="#444444"))
    db.session.commit()


def _mock_review_chat_model(monkeypatch):
    class _Resp:
        def __init__(self, content: str):
            self.content = content

    class _FakeModel:
        def invoke(self, messages):
            prompt = "\n".join(str(getattr(m, "content", "")) for m in messages)
            if "问题总结限制" in prompt or "# 问题列表" in prompt:
                return _Resp(
                    '{"total_summary":"本次提交整体质量不错，建议优先处理以下问题。",'
                    '"similary_issues":[{"title":"潜在风险问题","description":"建议优先修复相关风险点。","matched_issues":[1]}]}'
                )
            return _Resp(
                '[{"start_line":1,"end_line":1,"category_id":1,"severity_id":2,'
                '"description":"模拟问题","suggestion":"模拟建议"}]'
            )

    monkeypatch.setattr(llm_factory.ReviewModelFactory, "create_chat_model", lambda _settings: _FakeModel())


def _mock_clone_repository_step(monkeypatch):
    class _FakeCloneStep:
        name = "clone_repository"

        def run(self, context):
            context["repo_path"] = "/tmp/test-repo"
            context["clone_dir"] = "/tmp/test-clone"
            context["worktree_path"] = "/tmp/test-worktree"
            return context

    import code_review_platform.modules.review_system.pipeline as pipeline_module
    monkeypatch.setattr(pipeline_module, "CloneRepositoryStep", _FakeCloneStep)


def test_claim_task_sets_running_and_attempt_metadata():
    app = _create_test_app()
    with app.app_context():
        task_id = _insert_waiting_task()

        claimed = ReviewTaskService.claim_next_waiting_task()

        assert claimed is not None
        assert claimed.id == task_id
        assert claimed.status == "RUNNING"
        assert claimed.attempt_count == 1
        assert claimed.last_attempt_at is not None


def test_connector_registry_routes_by_source_type():
    app = _create_test_app()
    with app.app_context():
        connector = ConnectorRegistry.get_connector("gitlab")
        assert connector is not None


def test_executor_persists_issues_summary_and_dropped_reasons_when_report_fails(monkeypatch):
    app = _create_test_app()
    _mock_review_chat_model(monkeypatch)
    _mock_clone_repository_step(monkeypatch)

    class _FakeConnector:
        def get_pull_request_diff(self, pr_id: int):
            assert pr_id > 0
            return [
                {
                    "filename": "a.py",
                    "status": "MODIFIED",
                    "additions": 10,
                    "deletions": 1,
                    "unified_diff": "\\n".join(["+line"] * 400),
                    "is_raw": False,
                }
            ]

        def get_branch_files(self, pr_id: int, branch_role: str, filenames: list[str]):
            return {"files": [], "missing_files": [], "truncated_files": []}

        def report_review_result(self, pr_id: int, task_id: int, summary_markdown: str, issues: list[dict]):
            raise TimeoutError("report failed")

    with app.app_context():
        _seed_taxonomy()
        task_id = _insert_waiting_task()
        task = ReviewTaskService.claim_next_waiting_task()
        assert task is not None

        monkeypatch.setattr(ConnectorRegistry, "get_connector", lambda _source_type: _FakeConnector())

        executor = ReviewTaskExecutor(max_report_retries=1)
        executor.execute_task(task)

        db.session.refresh(task)
        assert task.status == "FAILED"
        assert task.summary_markdown is None
        assert task.dropped_reasons_json is not None
        assert task.dropped_reasons_json.get("file_slice_dropped") is not None
        assert ReviewIssue.query.filter_by(task_id=task.id).count() >= 1


def test_fetch_diff_failure_marks_failed_without_partial_issues(monkeypatch):
    app = _create_test_app()
    _mock_review_chat_model(monkeypatch)
    _mock_clone_repository_step(monkeypatch)

    class _BrokenConnector:
        def get_pull_request_diff(self, pr_id: int):
            raise RuntimeError("boom")

        def get_branch_files(self, pr_id: int, branch_role: str, filenames: list[str]):
            return {"files": [], "missing_files": [], "truncated_files": []}

        def report_review_result(self, pr_id: int, task_id: int, summary_markdown: str, issues: list[dict]):
            return {"external_comment_id": "1", "reported_at": "2026-01-01T00:00:00Z"}

    with app.app_context():
        _seed_taxonomy()
        _insert_waiting_task()
        task = ReviewTaskService.claim_next_waiting_task()
        assert task is not None

        monkeypatch.setattr(ConnectorRegistry, "get_connector", lambda _source_type: _BrokenConnector())

        executor = ReviewTaskExecutor(max_report_retries=1)
        executor.execute_task(task)

        db.session.refresh(task)
        assert task.status == "FAILED"
        assert ReviewIssue.query.filter_by(task_id=task.id).count() == 0


def test_markdown_file_is_skipped_from_issue_review(monkeypatch):
    app = _create_test_app()
    _mock_review_chat_model(monkeypatch)
    _mock_clone_repository_step(monkeypatch)

    seen = {"issues_count": -1, "summary_markdown": ""}

    class _Connector:
        def get_pull_request_diff(self, pr_id: int):
            return [
                {
                    "filename": "docs/readme.md",
                    "status": "MODIFIED",
                    "additions": 2,
                    "deletions": 0,
                    "unified_diff": "+doc line\n+another line",
                    "is_raw": False,
                }
            ]

        def get_branch_files(self, pr_id: int, branch_role: str, filenames: list[str]):
            return {"files": [], "missing_files": [], "truncated_files": []}

        def report_review_result(self, pr_id: int, task_id: int, summary_markdown: str, issues: list[dict]):
            seen["issues_count"] = len(issues)
            seen["summary_markdown"] = summary_markdown
            return {"external_comment_id": "x", "reported_at": "2026-01-01T00:00:00Z"}

    with app.app_context():
        _seed_taxonomy()
        _insert_waiting_task()
        task = ReviewTaskService.claim_next_waiting_task()
        assert task is not None
        monkeypatch.setattr(ConnectorRegistry, "get_connector", lambda _source_type: _Connector())
        executor = ReviewTaskExecutor(max_report_retries=1)
        executor.execute_task(task)

        db.session.refresh(task)
        assert task.status == "SUCCESS"
        assert seen["issues_count"] == 0
        assert "## 🤖 AI Code Review" in seen["summary_markdown"]


def test_summary_markdown_matches_template_structure(monkeypatch):
    app = _create_test_app()
    _mock_review_chat_model(monkeypatch)
    _mock_clone_repository_step(monkeypatch)

    class _Connector:
        def get_pull_request_diff(self, pr_id: int):
            return [
                {
                    "filename": "backend/src/a.py",
                    "status": "MODIFIED",
                    "additions": 2,
                    "deletions": 0,
                    "unified_diff": "+print('a')\n+print('b')",
                    "is_raw": False,
                }
            ]

        def get_branch_files(self, pr_id: int, branch_role: str, filenames: list[str]):
            return {
                "files": [
                    {
                        "filename": "backend/src/a.py",
                        "content": "line1\nline2\nline3\nline4\nline5",
                        "encoding": "utf-8",
                    }
                ],
                "missing_files": [],
                "truncated_files": [],
            }

        def report_review_result(self, pr_id: int, task_id: int, summary_markdown: str, issues: list[dict]):
            return {"external_comment_id": "x", "reported_at": "2026-01-01T00:00:00Z"}

    with app.app_context():
        _seed_taxonomy()
        _insert_waiting_task()
        task = ReviewTaskService.claim_next_waiting_task()
        assert task is not None
        monkeypatch.setattr(ConnectorRegistry, "get_connector", lambda _source_type: _Connector())

        captured = {}
        original_report = _Connector.report_review_result

        def _capture(self, pr_id: int, task_id: int, summary_markdown: str, issues: list[dict]):
            captured["md"] = summary_markdown
            return original_report(self, pr_id, task_id, summary_markdown, issues)

        monkeypatch.setattr(_Connector, "report_review_result", _capture)

        executor = ReviewTaskExecutor(max_report_retries=1)
        executor.execute_task(task)

        md = captured.get("md", "")
        assert md.startswith("## 🤖 AI Code Review")
        assert "运行时间：" in md
        assert "TyAiFlow CodeReview" in md
        assert "Status 成功" in md
        assert "本次提交发现问题：" in md
        assert "类问题：" in md
        assert "问题：" in md
        assert "## 潜在风险问题" in md
        assert "典型代码：" in md
        assert "问题描述：模拟问题" in md
        assert "```diff" in md
        assert "同类问题列表：" in md
        assert "描述：模拟问题" in md
        assert "backend/src/a.py:1" in md
        assert "](" not in "\n".join(line for line in md.splitlines() if "backend/src/a.py:1" in line)
