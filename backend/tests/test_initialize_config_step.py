from __future__ import annotations

from code_review_platform.modules.review_system.pipeline_steps.initialize_config_step import (
    InitializeConfigStep,
)


def test_initialize_config_step_injects_ignore_matcher():
    step = InitializeConfigStep(
        ignore_patterns_provider=lambda: ["docs/**", "*.md", "build/"]
    )
    context = {}
    step.run(context)

    matcher = context.get("is_ignored_file")
    assert callable(matcher)
    assert matcher("docs/a.py") is True
    assert matcher("readme.md") is True
    assert matcher("build/output/x.py") is True
    assert matcher("src/main.py") is False
