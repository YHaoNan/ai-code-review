from __future__ import annotations

from code_review_platform.modules.review_system.pipeline_steps.fetch_diff_step import (
    FetchDiffStep,
)


class _FakeConnector:
    def get_pull_request_diff(self, pr_id: int):
        assert pr_id == 1
        return [
            {"filename": "src/a.py", "status": "MODIFIED", "is_raw": False},
            {"filename": "docs/readme.md", "status": "MODIFIED", "is_raw": False},
        ]


def test_fetch_diff_step_filters_ignored_files():
    step = FetchDiffStep(_FakeConnector())
    context = {
        "pr_id": 1,
        "task_id": 2,
        "is_ignored_file": lambda path: path.startswith("docs/"),
    }

    step.run(context)

    assert context["files"] == [{"filename": "src/a.py", "status": "MODIFIED", "is_raw": False}]
