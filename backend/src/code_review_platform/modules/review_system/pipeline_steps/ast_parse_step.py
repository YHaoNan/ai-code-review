from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from ..ast_parsers import AstParser, PythonAstParser
from .base import PipelineContext, ReviewPipelineStep

logger = logging.getLogger(__name__)


class AstParseStep(ReviewPipelineStep):
    name = "ast_parse"

    def __init__(self, parsers: list[AstParser] | None = None) -> None:
        self.parsers = parsers or [PythonAstParser()]
        self._parser_by_suffix = self._build_parser_index(self.parsers)

    def run(self, context: PipelineContext) -> None:
        repo_path_raw = str(context.get("repo_path") or "").strip()
        if not repo_path_raw:
            logger.info("chain.astParse.skipped", extra={"reason": "NO_REPO_PATH"})
            return

        repo_path = Path(repo_path_raw)
        if not repo_path.exists() or not repo_path.is_dir():
            logger.warning(
                "chain.astParse.skipped",
                extra={"reason": "REPO_PATH_NOT_FOUND", "repo_path": str(repo_path)},
            )
            return

        ast_repo_path = repo_path.with_name(f"{repo_path.name}_ast")
        is_ignored = context.get("is_ignored_file")
        parsed_file_count = 0
        for file_path in repo_path.rglob("*"):
            if not file_path.is_file():
                continue
            if callable(is_ignored):
                relative_path = file_path.relative_to(repo_path).as_posix()
                if bool(is_ignored(relative_path)):
                    continue
            parser = self._parser_by_suffix.get(file_path.suffix.lower())
            if parser is None:
                continue
            try:
                file_content = file_path.read_text(encoding="utf-8", errors="replace")
                ast_payload = parser.build_ast(file_content)
                self._write_ast_file(
                    repo_path=repo_path,
                    ast_repo_path=ast_repo_path,
                    source_path=file_path,
                    ast_payload=ast_payload,
                )
                parsed_file_count += 1
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "chain.astParse.file.failed",
                    extra={"file_path": str(file_path), "error": str(exc)},
                )

        context["ast_repo_path"] = str(ast_repo_path)
        context["ast_path"] = str(ast_repo_path)
        context["ast_file_count"] = parsed_file_count
        logger.info(
            "chain.astParse.done",
            extra={"repo_path": str(repo_path), "ast_repo_path": str(ast_repo_path), "ast_file_count": parsed_file_count},
        )

    @staticmethod
    def _build_parser_index(parsers: list[AstParser]) -> dict[str, AstParser]:
        parser_by_suffix: dict[str, AstParser] = {}
        for parser in parsers:
            for suffix in parser.support_suffix():
                normalized = str(suffix or "").strip().lower()
                if not normalized:
                    continue
                if not normalized.startswith("."):
                    normalized = f".{normalized}"
                parser_by_suffix[normalized] = parser
        return parser_by_suffix

    @staticmethod
    def _write_ast_file(
        *,
        repo_path: Path,
        ast_repo_path: Path,
        source_path: Path,
        ast_payload: Any,
    ) -> None:
        relative = source_path.relative_to(repo_path)
        ast_file_path = ast_repo_path / relative
        ast_file_path = ast_file_path.with_name(f"{ast_file_path.name}.ast")
        ast_file_path.parent.mkdir(parents=True, exist_ok=True)
        ast_file_path.write_text(
            AstParseStep._serialize_ast_payload(ast_payload),
            encoding="utf-8",
        )

    @staticmethod
    def _serialize_ast_payload(ast_payload: Any) -> str:
        try:
            return json.dumps(ast_payload, ensure_ascii=False, indent=2)
        except TypeError:
            return str(ast_payload)
