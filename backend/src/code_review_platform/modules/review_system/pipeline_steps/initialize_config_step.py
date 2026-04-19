from __future__ import annotations

import fnmatch
from pathlib import Path
from typing import Callable

from ...config_management.service import OtherConfigService
from .base import PipelineContext, ReviewPipelineStep


class _IgnoreMatcher:
    def __init__(self, patterns: list[str]) -> None:
        self._rules: list[tuple[str, bool]] = []
        for raw in patterns:
            pattern = str(raw or "").strip().replace("\\", "/")
            if not pattern:
                continue
            if pattern.startswith("./"):
                pattern = pattern[2:]
            is_dir = pattern.endswith("/")
            if is_dir:
                pattern = pattern.rstrip("/")
            self._rules.append((pattern, is_dir))
        self._lookup_cache: dict[str, bool] = {}

    def match(self, path: str) -> bool:
        key = path.replace("\\", "/").lstrip("./")
        if key in self._lookup_cache:
            return self._lookup_cache[key]

        matched = self._match_uncached(key)
        self._lookup_cache[key] = matched
        return matched

    def _match_uncached(self, path: str) -> bool:
        basename = path.rsplit("/", 1)[-1]
        wrapped = f"/{path}/"
        for pattern, is_dir in self._rules:
            if is_dir:
                if (
                    path == pattern
                    or path.startswith(f"{pattern}/")
                    or f"/{pattern}/" in wrapped
                ):
                    return True
                continue

            if "/" in pattern:
                if fnmatch.fnmatchcase(path, pattern):
                    return True
            else:
                if fnmatch.fnmatchcase(basename, pattern):
                    return True
        return False


class InitializeConfigStep(ReviewPipelineStep):
    name = "initialize_config"

    def __init__(
        self, ignore_patterns_provider: Callable[[], list[str]] | None = None
    ) -> None:
        self._ignore_patterns_provider = ignore_patterns_provider or self._load_ignore_patterns

    @staticmethod
    def _load_ignore_patterns() -> list[str]:
        payload = OtherConfigService.get_ignorefiles()
        rows = payload.get("value")
        if not isinstance(rows, list):
            return []
        return [str(item) for item in rows if str(item or "").strip()]

    def run(self, context: PipelineContext) -> None:
        ignore_patterns = self._ignore_patterns_provider()
        matcher = _IgnoreMatcher(ignore_patterns)

        def is_ignored_file(file_path: str) -> bool:
            text = str(file_path or "").strip()
            if not text:
                return False
            path = Path(text)
            repo_raw = str(context.get("repo_path") or "").strip()
            if repo_raw:
                try:
                    relative = path.relative_to(Path(repo_raw))
                    normalized = relative.as_posix()
                except ValueError:
                    normalized = text.replace("\\", "/")
            else:
                normalized = text.replace("\\", "/")
            return matcher.match(normalized)

        context["ignorefile_patterns"] = ignore_patterns
        context["is_ignored_file"] = is_ignored_file
