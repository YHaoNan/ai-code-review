from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, is_dataclass
import json
from pathlib import Path
import time
from enum import Enum
from typing import Any

from code_review_platform.modules.ast_parser import PythonParseResult, PythonParserService


SKIP_DIRS = {".git", ".idea", ".pytest_cache", ".venv", "__pycache__", "node_modules"}


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _project_python_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*.py"):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        files.append(path)
    return sorted(files)


def _parse_file(path: Path) -> tuple[Path, PythonParseResult]:
    return path, PythonParserService.parse_source(path.read_text(encoding="utf-8"))


def _json_default(value: Any) -> Any:
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, Enum):
        return value.value
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _ast_output_path(root: Path, output_dir: Path, source_file: Path) -> Path:
    relative = source_file.relative_to(root)
    return output_dir / relative.with_suffix(relative.suffix + ".json")


def _write_ast_file(root: Path, output_dir: Path, item: tuple[Path, PythonParseResult]) -> Path:
    source_file, result = item
    output_path = _ast_output_path(root, output_dir, source_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(result, default=_json_default, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    return output_path


def test_build_current_project_python_ast_index_with_8_threads():
    root = _project_root()
    output_dir = root / "ast"
    output_dir.mkdir(parents=True, exist_ok=True)

    python_files = _project_python_files(root)

    started_at = time.perf_counter()
    with ThreadPoolExecutor(max_workers=8) as executor:
        index = dict(executor.map(_parse_file, python_files))
    output_paths = [_write_ast_file(root, output_dir, item) for item in index.items()]
    elapsed_ms = (time.perf_counter() - started_at) * 1000

    print(f"AST indexed {len(index)} Python files from {root}")
    print(f"AST files written to {output_dir}")
    print(f"AST indexing elapsed {elapsed_ms:.2f} ms")
    assert len(index) == len(python_files)
    assert len(output_paths) == len(python_files)
