from __future__ import annotations

from code_review_platform.modules.review_system.pipeline import ReviewPipeline
from code_review_platform.modules.review_system import llm_factory


class _FakeConnector:
    def get_pull_request_diff(self, pr_id: int):
        return []

    def get_branch_files(self, pr_id: int, branch_role: str, filenames: list[str]):
        return {"files": [], "missing_files": [], "truncated_files": []}

    def report_review_result(self, pr_id: int, task_id: int, summary_markdown: str, issues: list[dict]):
        return {"external_comment_id": "x", "reported_at": "2026-01-01T00:00:00Z"}


def test_review_pipeline_uses_single_mutable_context_and_ignores_step_return_value():
    pipeline = ReviewPipeline.__new__(ReviewPipeline)
    context_ids: list[int] = []

    class _StepA:
        name = "step_a"

        def run(self, context):
            context_ids.append(id(context))
            context["summary_markdown"] = "## Test Summary\n\nBody"
            context["issues"] = [{"filename": "a.py"}]
            context["dropped_stats_json"] = {"file_slice_dropped_count": 0}
            context["dropped_reasons_json"] = {"pr_issue_limit_reached": False}
            return {"summary_markdown": "SHOULD_BE_IGNORED", "issues": []}

    class _StepB:
        name = "step_b"

        def run(self, context):
            context_ids.append(id(context))
            context["issues"].append({"filename": "b.py"})

    pipeline.steps = [_StepA(), _StepB()]

    summary_markdown, issues, dropped_stats, dropped_reasons = pipeline.run(pr_id=1, task_id=1)

    assert len(context_ids) == 2
    assert context_ids[0] == context_ids[1]
    assert len(issues) == 2
    assert summary_markdown.startswith("## Test Summary")
    assert "运行时间：" in summary_markdown
    assert dropped_stats == {"file_slice_dropped_count": 0}
    assert dropped_reasons == {"pr_issue_limit_reached": False}


def test_review_pipeline_places_ast_parse_step_after_clone(monkeypatch):
    monkeypatch.setattr(llm_factory.ReviewModelFactory, "create_chat_model", lambda _settings: object())
    pipeline = ReviewPipeline(connector=_FakeConnector(), settings={})
    step_names = [step.name for step in pipeline.steps]
    assert step_names[:5] == ["initialize_config", "clone_repository", "ast_parse", "fetch_diff", "relation_context"]
