from __future__ import annotations

from pathlib import Path

import pytest

from code_review_platform.modules.review_system.prompt_loader import PromptTemplateLoader


def test_prompt_loader_renders_required_variables(tmp_path: Path):
    prompt_path = tmp_path / "a.md"
    prompt_path.write_text("A=${A};B=${B}", encoding="utf-8")
    loader = PromptTemplateLoader(tmp_path)

    rendered = loader.render("a.md", {"A": "1", "B": "2"})

    assert rendered == "A=1;B=2"


def test_prompt_loader_raises_when_variable_missing(tmp_path: Path):
    prompt_path = tmp_path / "a.md"
    prompt_path.write_text("A=${A};B=${B}", encoding="utf-8")
    loader = PromptTemplateLoader(tmp_path)

    with pytest.raises(ValueError):
        loader.render("a.md", {"A": "1"})
