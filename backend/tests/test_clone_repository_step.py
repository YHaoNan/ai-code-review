from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from code_review_platform.app import create_app
from code_review_platform.extensions import db
from code_review_platform.modules.review_system.errors import CloneError
from code_review_platform.modules.review_system.git_utils import check_git_available
from code_review_platform.modules.review_system.models import PullRequest
from code_review_platform.modules.review_system.pipeline_steps.clone_repository_step import (
    CloneRepositoryStep,
)


def _create_test_app():
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_URL": "mysql+pymysql://u:p@127.0.0.1:3306/db",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SQLALCHEMY_ENGINE_OPTIONS": {},
            "GITLAB_WEBHOOK_TOKEN": "test-webhook-token",
            "GITLAB_ACCESS_TOKEN": "test-access-token",
            "REVIEW_TASK_POLLING_ENABLED": False,
            "MAX_FILE_ISSUE": 2,
            "MAX_PR_ISSUE": 3,
            "MAX_FILE_SLICE": 2,
            "MODEL_CONTEXT_SAFE_RATIO": 0.8,
            "MAX_CONCURRENT_JOB": 2,
            "MAX_CONCURRENT_REVIEW": 2,
            "REVIEW_MODEL_NAME": "gpt-test",
            "REVIEW_MODEL_API_KEY": "test-key",
            "REVIEW_MODEL_BASE_URL": "https://example.invalid/v1",
            "REVIEW_MODEL_MAX_CONTEXT_TOKENS": 200,
            "REPO_STORAGE_PATH": "/tmp/test-repos",
            "REPO_CLONE_TIMEOUT_SECONDS": 300,
        }
    )
    with app.app_context():
        db.create_all()
    return app


def _insert_pull_request(head_sha: str = "abc123def456") -> int:
    pr = PullRequest(
        source_type="gitlab",
        repo_external_id="123",
        pr_external_id="2001",
        pr_iid="12",
        title="feat: test",
        web_url="https://gitlab.example.com/group/project/-/merge_requests/12",
        author_username="alice",
        status="OPEN",
        connector_payload_json={"schema_version": 1},
        head_branch="feature/x",
        base_branch="main",
        head_sha=head_sha,
    )
    db.session.add(pr)
    db.session.commit()
    return pr.id


def test_check_git_available():
    available, message = check_git_available()
    assert available is True
    assert "git version" in message


def test_clone_repository_step_creates_context():
    app = _create_test_app()
    with app.app_context():
        pr_id = _insert_pull_request()

        context = {
            "pr_id": pr_id,
            "task_id": 1,
        }

        step = CloneRepositoryStep()

        mock_connector = MagicMock()
        mock_connector.build_clone_url.return_value = "https://oauth2:token@gitlab.example.com/group/project.git"

        with patch(
            "code_review_platform.modules.review_system.pipeline_steps.clone_repository_step.ConnectorRegistry.get_connector",
            return_value=mock_connector,
        ):
            with patch(
                "code_review_platform.modules.review_system.pipeline_steps.clone_repository_step.clone_repository"
            ) as mock_clone:
                mock_clone.return_value = None

                result = step.run(context)

        assert "repo_path" in result
        assert "pr_1_task_1" in result["repo_path"]
        mock_connector.build_clone_url.assert_called_once_with(pr_id)
        mock_clone.assert_called_once()


def test_clone_repository_step_fails_without_head_sha():
    app = _create_test_app()
    with app.app_context():
        pr_id = _insert_pull_request(head_sha=None)

        context = {
            "pr_id": pr_id,
            "task_id": 1,
        }

        step = CloneRepositoryStep()

        with pytest.raises(CloneError) as exc_info:
            step.run(context)

        assert "no head_sha" in str(exc_info.value).lower()


def test_cleanup_repo_removes_directory(tmp_path):
    test_dir = tmp_path / "test_repo"
    test_dir.mkdir()
    (test_dir / "file.txt").write_text("test")

    assert test_dir.exists()

    CloneRepositoryStep.cleanup_repo(test_dir)

    assert not test_dir.exists()


def test_cleanup_repo_handles_nonexistent_path():
    CloneRepositoryStep.cleanup_repo("/nonexistent/path/that/does/not/exist")
