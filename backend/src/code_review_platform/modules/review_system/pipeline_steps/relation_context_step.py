from __future__ import annotations

import logging
from io import StringIO
from pathlib import Path
from typing import Any

try:
    from unidiff import PatchSet
except Exception:  # noqa: BLE001
    PatchSet = None

from .base import PipelineContext, ReviewPipelineStep

logger = logging.getLogger(__name__)


class RelationContextStep(ReviewPipelineStep):
    name = "relation_context"

    def run(self, context: PipelineContext) -> None:
        files = list(context.get("files") or [])
        repo_path = Path(str(context.get("repo_path") or ""))
        ast_path = Path(
            str(context.get("ast_path") or context.get("ast_repo_path") or "")
        )
        if not ast_path:
            return

        relation_contexts: list[dict[str, Any]] = []
        for file_diff in files:
            filename = str(file_diff.get("filename") or "")
            if not filename:
                continue
            if bool(file_diff.get("is_raw")) or str(file_diff.get("status") or "") == "DELETED":
                continue

            relative_file_path = Path(filename)
            repo_file_path = str(repo_path / relative_file_path)

            ast_file_path: str | None = None

            candidate = ast_path / relative_file_path
            candidate = candidate.with_name(f"{candidate.name}.ast")
            if candidate.exists():
                ast_file_path = str(candidate)

            unified_diff = str(file_diff.get("unified_diff") or "")
            changed_blocks = self._extract_changed_blocks(
                unified_diff=unified_diff,
                file_path=filename,
            )

            relation_contexts.append(
                {
                    "filename": filename,
                    "repo_file_path": repo_file_path,
                    "ast_file_path": ast_file_path,
                    "changed_blocks": changed_blocks,
                }
            )

        context["relation_contexts"] = relation_contexts

    def _extract_changed_blocks(self, *, unified_diff: str, file_path: str) -> list[dict[str, Any]]:
        if not unified_diff.strip() or PatchSet is None:
            return []

        try:
            patches = PatchSet(StringIO(self._normalize_unified_diff_text(file_path=file_path, unified_diff=unified_diff)))
        except Exception as exc:  # noqa: BLE001
            logger.warning("chain.relationContext.diff.parse.failed", extra={"error": str(exc)})
            return []

        blocks: list[dict[str, Any]] = []
        for patch in patches:
            for hunk in patch:
                current_start: int | None = None
                current_end: int | None = None
                current_lines: list[str] = []

                for line in hunk:
                    is_added = str(getattr(line, "line_type", "")) == "+"
                    target_line_no = getattr(line, "target_line_no", None)
                    text = str(line).rstrip("\n")
                    if text.startswith("+"):
                        text = text[1:]

                    if is_added and isinstance(target_line_no, int):
                        if current_start is None:
                            current_start = target_line_no
                            current_end = target_line_no
                            current_lines = [text]
                            continue

                        if current_end is not None and target_line_no == current_end + 1:
                            current_end = target_line_no
                            current_lines.append(text)
                            continue

                        blocks.append(
                            {
                                "start_line": current_start,
                                "end_line": current_end,
                                "lines": current_lines,
                            }
                        )
                        current_start = target_line_no
                        current_end = target_line_no
                        current_lines = [text]
                        continue

                    if current_start is not None:
                        blocks.append(
                            {
                                "start_line": current_start,
                                "end_line": current_end,
                                "lines": current_lines,
                            }
                        )
                        current_start = None
                        current_end = None
                        current_lines = []

                if current_start is not None:
                    blocks.append(
                        {
                            "start_line": current_start,
                            "end_line": current_end,
                            "lines": current_lines,
                        }
                    )

        return blocks

    @staticmethod
    def _normalize_unified_diff_text(*, file_path: str, unified_diff: str) -> str:
        body = str(unified_diff or "").strip("\n")
        if not body:
            body = "@@ -1,0 +1,0 @@"
        if not body.startswith(("diff --git", "--- ")):
            if "@@" not in body:
                raw_lines = body.splitlines() or [""]
                if not any(line.startswith(("+", "-", " ")) for line in raw_lines):
                    raw_lines = [f"+{line}" for line in raw_lines]
                source_length = sum(1 for line in raw_lines if not line.startswith("+"))
                target_length = sum(1 for line in raw_lines if not line.startswith("-"))
                body = (
                    f"@@ -1,{max(0, source_length)} +1,{max(0, target_length)} @@\n"
                    + "\n".join(raw_lines)
                )
            body = f"--- a/{file_path}\n+++ b/{file_path}\n{body}"
        return body
