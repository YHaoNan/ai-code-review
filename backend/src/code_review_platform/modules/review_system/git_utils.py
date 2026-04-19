import logging
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class GitCommandError(Exception):
    def __init__(self, message: str, returncode: int, stderr: str):
        super().__init__(message)
        self.returncode = returncode
        self.stderr = stderr


def check_git_available() -> tuple[bool, str]:
    git_path = shutil.which("git")
    if not git_path:
        return False, "git command not found in PATH"

    try:
        result = subprocess.run(
            ["git", "--version"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode != 0:
            return False, f"git --version failed: {result.stderr}"

        version_match = re.search(r"git version (\d+\.\d+\.\d+)", result.stdout)
        version = version_match.group(1) if version_match else "unknown"

        return True, f"git version {version} available at {git_path}"

    except subprocess.TimeoutExpired:
        return False, "git --version timed out"
    except Exception as e:
        return False, f"Error checking git availability: {e}"


def _run_git_command(
    args: list[str],
    cwd: Optional[Path] = None,
    timeout: int = 300,
    env: Optional[dict[str, str]] = None,
) -> str:
    logger.debug(f"Running git command: {' '.join(args)}")

    run_env = os.environ.copy()
    if env:
        run_env.update(env)

    try:
        result = subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=run_env,
        )

        if result.returncode != 0:
            raise GitCommandError(
                f"Git command failed: {' '.join(args)}",
                returncode=result.returncode,
                stderr=result.stderr,
            )

        return result.stdout.strip()

    except subprocess.TimeoutExpired:
        raise GitCommandError(
            f"Git command timed out after {timeout}s: {' '.join(args)}",
            returncode=-1,
            stderr="Timeout",
        )


def clone_repository(
    repo_url: str,
    clone_path: Path,
    timeout: int = 300,
) -> None:
    """Shallow clone repository to specified directory."""
    clone_path.parent.mkdir(parents=True, exist_ok=True)

    args = [
        "git", "clone",
        "--depth", "1",
        "--single-branch",
        "--no-tags",
        "--no-hardlinks",
        "--progress",
        repo_url,
        str(clone_path),
    ]

    _run_git_command(args, timeout=timeout)
    logger.info(f"Cloned repository to {clone_path}")
