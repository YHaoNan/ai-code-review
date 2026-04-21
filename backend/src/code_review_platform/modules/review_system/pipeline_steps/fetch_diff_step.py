from __future__ import annotations

import logging
from typing import Any

from ..contracts import SourceConnector
from ..errors import FetchDiffError
from .base import PipelineContext, ReviewPipelineStep

logger = logging.getLogger(__name__)


class FetchDiffStep(ReviewPipelineStep):
    name = "fetch_diff"

    def __init__(self, connector: SourceConnector) -> None:
        self.connector = connector

    def run(self, context: PipelineContext) -> None:
        pr_id = int(context["pr_id"])
        task_id = int(context["task_id"])
        files = self._fetch_diff(pr_id=pr_id, task_id=task_id)
        is_ignored = context.get("is_ignored_file")
        if callable(is_ignored):
            files = [
                file
                for file in files
                if not bool(is_ignored(str(file.get("filename") or "")))
            ]
        context["files"] = files

    def _fetch_diff(self, *, pr_id: int, task_id: int) -> list[dict[str, Any]]:
        logger.info("chain.fetchDiff.start", extra={"task_id": task_id, "pr_id": pr_id})
        try:
            files = self.connector.get_pull_request_diff(pr_id)
        except Exception as exc:  # noqa: BLE001
            logger.exception("chain.fetchDiff.failed", extra={"task_id": task_id, "pr_id": pr_id})
            raise FetchDiffError(str(exc)) from exc
        logger.info(
            "chain.fetchDiff.done",
            extra={"task_id": task_id, "pr_id": pr_id, "file_count": len(files)},
        )
        return files
