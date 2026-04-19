from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import Any

from flask import current_app

from ..contracts import ConnectorRegistry
from ..errors import CloneError
from ..git_utils import GitCommandError, clone_repository
from ..models import PullRequest
from .base import PipelineContext, ReviewPipelineStep

logger = logging.getLogger(__name__)


class CloneRepositoryStep(ReviewPipelineStep):
    name = "clone_repository"

    def run(self, context: PipelineContext) -> PipelineContext:
        pr_id = int(context["pr_id"])
        task_id = int(context["task_id"])

        pr = PullRequest.query.get(pr_id)
        if not pr:
            raise CloneError(f"Pull request {pr_id} not found")

        if not pr.head_sha:
            raise CloneError(f"Pull request {pr_id} has no head_sha")

        storage_path = Path(current_app.config.get("REPO_STORAGE_PATH", "/tmp/code-review-repos"))
        clone_timeout = int(current_app.config.get("REPO_CLONE_TIMEOUT_SECONDS", 300))

        clone_dir = storage_path / f"pr_{pr_id}_task_{task_id}"

        connector = ConnectorRegistry.get_connector(pr.source_type)
        clone_url = connector.build_clone_url(pr_id)

        try:
            if clone_dir.exists():
                shutil.rmtree(clone_dir)

            clone_repository(clone_url, clone_dir, timeout=clone_timeout)

            context["repo_path"] = str(clone_dir)
            logger.info(f"Cloned repository for PR {pr_id} to {clone_dir}")

        except GitCommandError as e:
            logger.error(f"Clone failed for PR {pr_id}: {e.stderr}")
            raise CloneError(f"Git clone failed: {e.stderr}") from e
        except Exception as e:
            logger.error(f"Clone failed for PR {pr_id}: {e}")
            raise CloneError(str(e)) from e

        return context

    @staticmethod
    def cleanup_repo(repo_path: Path | str) -> None:
        """Clean up cloned repository directory."""
        repo_path = Path(repo_path)
        if repo_path.exists():
            shutil.rmtree(repo_path, ignore_errors=True)
            logger.info(f"Cleaned up repo: {repo_path}")
