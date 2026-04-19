from __future__ import annotations

from pathlib import Path

from code_review_platform.modules.review_system.pipeline_steps.relation_context_step import (
    RelationContextStep,
)


def test_relation_context_step_builds_continuous_added_line_blocks(tmp_path: Path):
    repo_path = tmp_path / "repo"
    ast_path = tmp_path / "repo_ast"
    source_file = repo_path / "backend" / "a.py"
    ast_file = ast_path / "backend" / "a.py.ast"
    source_file.parent.mkdir(parents=True, exist_ok=True)
    ast_file.parent.mkdir(parents=True, exist_ok=True)
    source_file.write_text("print('ok')\n", encoding="utf-8")
    ast_file.write_text('{"type":"Module"}', encoding="utf-8")

    unified_diff = (
        "--- a/backend/a.py\n"
        "+++ b/backend/a.py\n"
        "@@ -1,2 +1,5 @@\n"
        " line1\n"
        "+add1\n"
        "+add2\n"
        " line2\n"
        "+add3\n"
    )
    context = {
        "repo_path": str(repo_path),
        "ast_path": str(ast_path),
        "files": [
            {
                "filename": "backend/a.py",
                "status": "MODIFIED",
                "unified_diff": unified_diff,
                "is_raw": False,
            }
        ],
    }

    step = RelationContextStep()
    step.run(context)

    relation_contexts = context.get("relation_contexts")
    assert isinstance(relation_contexts, list)
    assert len(relation_contexts) == 1
    file_ctx = relation_contexts[0]
    assert file_ctx["filename"] == "backend/a.py"
    assert file_ctx["repo_file_path"] == str(source_file)
    assert file_ctx["ast_file_path"] == str(ast_file)
    assert file_ctx["changed_blocks"] == [
        {"start_line": 2, "end_line": 3, "lines": ["add1", "add2"]},
        {"start_line": 5, "end_line": 5, "lines": ["add3"]},
    ]


def test_relation_context_step_parses_headerless_unified_diff(tmp_path: Path):
    repo_path = tmp_path / "repo"
    source_file = repo_path / "backend" / "a.py"
    source_file.parent.mkdir(parents=True, exist_ok=True)
    source_file.write_text("x=1\n", encoding="utf-8")

    context = {
        "repo_path": str(repo_path),
        "files": [
            {
                "filename": "backend/a.py",
                "status": "MODIFIED",
                "unified_diff": "+line1\n+line2\n context\n+line3",
                "is_raw": False,
            }
        ],
    }

    step = RelationContextStep()
    step.run(context)

    relation_contexts = context.get("relation_contexts")
    assert isinstance(relation_contexts, list)
    assert len(relation_contexts) == 1
    assert relation_contexts[0]["changed_blocks"] == [
        {"start_line": 1, "end_line": 2, "lines": ["line1", "line2"]},
        {"start_line": 4, "end_line": 4, "lines": ["line3"]},
    ]


def test_relation_context_step_parses_only_added_lines_diff(tmp_path: Path):
    repo_path = tmp_path / "repo"
    source_file = repo_path / "backend" / "a.py"
    source_file.parent.mkdir(parents=True, exist_ok=True)
    source_file.write_text("", encoding="utf-8")

    context = {
        "repo_path": str(repo_path),
        "files": [
            {
                "filename": "backend/a.py",
                "status": "MODIFIED",
                "unified_diff": "+line1\n+line2\n+line3",
                "is_raw": False,
            }
        ],
    }

    step = RelationContextStep()
    step.run(context)

    relation_contexts = context.get("relation_contexts")
    assert isinstance(relation_contexts, list)
    assert len(relation_contexts) == 1
    assert relation_contexts[0]["changed_blocks"] == [
        {"start_line": 1, "end_line": 3, "lines": ["line1", "line2", "line3"]},
    ]
