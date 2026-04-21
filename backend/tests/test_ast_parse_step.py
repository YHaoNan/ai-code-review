from __future__ import annotations

from pathlib import Path

from code_review_platform.modules.review_system.pipeline_steps.ast_parse_step import AstParseStep


def test_ast_parse_step_writes_ast_files_with_repo_structure(tmp_path: Path):
    repo_path = tmp_path / "repo_path"
    source_file = repo_path / "backend" / "a.py"
    markdown_file = repo_path / "docs" / "readme.md"
    source_file.parent.mkdir(parents=True, exist_ok=True)
    markdown_file.parent.mkdir(parents=True, exist_ok=True)
    source_file.write_text("def hello(name):\n    return f'hi {name}'\n", encoding="utf-8")
    markdown_file.write_text("# no ast", encoding="utf-8")

    context = {
        "repo_path": str(repo_path),
        "is_ignored_file": lambda path: path == "backend/a.py",
    }
    step = AstParseStep()
    step.run(context)

    ast_repo_path = tmp_path / "repo_path_ast"
    ast_file_path = ast_repo_path / "backend" / "a.py.ast"
    assert not ast_file_path.exists()
    assert not (ast_repo_path / "docs" / "readme.md.ast").exists()
    assert context["ast_repo_path"] == str(ast_repo_path)
    assert context["ast_file_count"] == 0
