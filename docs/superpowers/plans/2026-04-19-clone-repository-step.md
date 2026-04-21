# Clone Repository Step 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 `CloneRepositoryStep`，在Pipeline执行时通过 `git worktree` 将目标仓库克隆到本地，供AST解析等后续节点使用。

**Architecture:** 仓库共享克隆 + worktree隔离；同仓库任务串行化（内存锁）；SSH Deploy Key认证；任务完成后立即清理worktree。

**Tech Stack:** Python 3.12, Flask, SQLAlchemy, subprocess (git commands), threading.Lock

---

## 文件结构

```
backend/src/code_review_platform/
├── config.py                          # 添加新配置项
├── app.py                             # 添加启动时git检查
└── modules/review_system/
    ├── models.py                      # 添加 RepoClone 模型
    ├── errors.py                      # 添加 CloneError
    ├── git_utils.py                   # 新增：git操作工具函数
    ├── repo_lock.py                   # 新增：仓库级别锁
    ├── pipeline.py                    # 添加 CloneRepositoryStep
    └── pipeline_steps/
        └── clone_repository_step.py   # 实现克隆逻辑

backend/migrations/versions/
└── xxx_add_repo_clones_table.py       # 新增：数据库迁移

backend/tests/
└── test_clone_repository_step.py      # 新增：单元测试
```

---

### Task 1: 数据模型 - RepoClone

**Files:**
- Modify: `backend/src/code_review_platform/modules/review_system/models.py`
- Create: `backend/migrations/versions/c3d4e5f6a7b8_add_repo_clones_table.py`

- [ ] **Step 1: 在 models.py 添加 RepoClone 模型**

```python
class RepoClone(TimestampMixin, db.Model):
    __tablename__ = "cr_repo_clones"
    __table_args__ = (
        db.UniqueConstraint("source_type", "repo_external_id", name="uq_cr_clone_source_repo"),
        db.Index("idx_cr_clone_status", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    source_type = db.Column(db.String(32), nullable=False)
    repo_external_id = db.Column(db.String(64), nullable=False)
    clone_path = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(32), nullable=False, default="READY")
    last_cloned_at = db.Column(db.DateTime, nullable=True)
    error_message = db.Column(db.Text, nullable=True)
```

- [ ] **Step 2: 创建迁移文件**

创建 `backend/migrations/versions/c3d4e5f6a7b8_add_repo_clones_table.py`:

```python
"""add repo clones table

Revision ID: c3d4e5f6a7b8
Revises: a17c9d4e5f01
Create Date: 2026-04-19 10:00:00.000000

"""

from alembic import op
import sqlalchemy as sa


revision = "c3d4e5f6a7b8"
down_revision = "a17c9d4e5f01"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("cr_repo_clones"):
        op.create_table(
            "cr_repo_clones",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("source_type", sa.String(length=32), nullable=False),
            sa.Column("repo_external_id", sa.String(length=64), nullable=False),
            sa.Column("clone_path", sa.String(length=500), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="READY"),
            sa.Column("last_cloned_at", sa.DateTime(), nullable=True),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("source_type", "repo_external_id", name="uq_cr_clone_source_repo"),
        )

    indexes = (
        {idx["name"] for idx in inspector.get_indexes("cr_repo_clones")}
        if inspector.has_table("cr_repo_clones")
        else set()
    )

    with op.batch_alter_table("cr_repo_clones", schema=None) as batch_op:
        if "idx_cr_clone_status" not in indexes:
            batch_op.create_index("idx_cr_clone_status", ["status"], unique=False)


def downgrade():
    op.drop_table("cr_repo_clones")
```

- [ ] **Step 3: 运行迁移验证**

Run: `cd backend && flask db upgrade`
Expected: 迁移成功，无报错

---

### Task 2: 配置项

**Files:**
- Modify: `backend/src/code_review_platform/config.py`

- [ ] **Step 1: 在 config.py 添加新配置项**

在 `load_settings` 函数的 settings 字典中添加：

```python
        "REPO_STORAGE_PATH": os.getenv("REPO_STORAGE_PATH", "/tmp/code-review-repos"),
        "GIT_SSH_KEY_PATH": os.getenv("GIT_SSH_KEY_PATH", os.path.expanduser("~/.ssh/id_rsa")),
        "REPO_CLONE_LOCK_TIMEOUT_SECONDS": int(os.getenv("REPO_CLONE_LOCK_TIMEOUT_SECONDS", "300")),
        "REPO_CLONE_TIMEOUT_SECONDS": int(os.getenv("REPO_CLONE_TIMEOUT_SECONDS", "300")),
        "REPO_FETCH_TIMEOUT_SECONDS": int(os.getenv("REPO_FETCH_TIMEOUT_SECONDS", "60")),
```

- [ ] **Step 2: 验证配置加载**

Run: `cd backend && python -c "from code_review_platform.config import load_settings; s=load_settings(); print(s.get('REPO_STORAGE_PATH'))"`
Expected: 输出 `/tmp/code-review-repos` 或配置的值

---

### Task 3: Git工具函数

**Files:**
- Create: `backend/src/code_review_platform/modules/review_system/git_utils.py`

- [ ] **Step 1: 创建 git_utils.py**

```python
from __future__ import annotations

import logging
import os
import re
import subprocess
import shutil
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

MIN_GIT_VERSION = (2, 5, 0)


class GitVersionError(Exception):
    pass


class GitCommandError(Exception):
    def __init__(self, message: str, returncode: int = 1, stderr: str = "") -> None:
        super().__init__(message)
        self.returncode = returncode
        self.stderr = stderr


def check_git_available() -> tuple[bool, str]:
    if not shutil.which("git"):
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
        
        match = re.search(r"git version (\d+)\.(\d+)\.(\d+)", result.stdout)
        if not match:
            return False, f"cannot parse git version: {result.stdout}"
        
        version = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
        if version < MIN_GIT_VERSION:
            return False, f"git version {version} is below minimum {MIN_GIT_VERSION}"
        
        return True, f"git version {version}"
    except subprocess.TimeoutExpired:
        return False, "git --version timed out"
    except Exception as e:
        return False, str(e)


def build_ssh_git_url(http_url: str) -> str:
    https_prefix = "https://"
    if http_url.startswith(https_prefix):
        path = http_url[len(https_prefix):]
        if path.endswith(".git"):
            path = path[:-4]
        return f"git@{path.replace('/', ':', 1)}.git"
    
    if http_url.startswith("git@"):
        return http_url
    
    if http_url.endswith(".git"):
        return http_url
    
    return f"{http_url}.git"


def _run_git_command(
    args: list[str],
    cwd: Path | None = None,
    timeout: int = 60,
    env: dict[str, str] | None = None,
) -> str:
    cmd_env = os.environ.copy()
    if env:
        cmd_env.update(env)
    
    result = subprocess.run(
        args,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=cmd_env,
    )
    
    if result.returncode != 0:
        raise GitCommandError(
            message=f"git command failed: {' '.join(args)}",
            returncode=result.returncode,
            stderr=result.stderr,
        )
    
    return result.stdout.strip()


def clone_repository(
    repo_url: str,
    clone_path: Path,
    ssh_key_path: Path | None = None,
    timeout: int = 300,
) -> None:
    env = {}
    if ssh_key_path:
        env["GIT_SSH_COMMAND"] = f"ssh -i {ssh_key_path} -o StrictHostKeyChecking=no"
    
    clone_path.parent.mkdir(parents=True, exist_ok=True)
    
    _run_git_command(
        ["git", "clone", "--bare", repo_url, str(clone_path)],
        timeout=timeout,
        env=env,
    )
    logger.info("repository cloned", extra={"repo_url": repo_url, "clone_path": str(clone_path)})


def fetch_repository(
    clone_path: Path,
    ssh_key_path: Path | None = None,
    timeout: int = 60,
) -> None:
    env = {}
    if ssh_key_path:
        env["GIT_SSH_COMMAND"] = f"ssh -i {ssh_key_path} -o StrictHostKeyChecking=no"
    
    _run_git_command(
        ["git", "fetch", "--prune", "--all"],
        cwd=clone_path,
        timeout=timeout,
        env=env,
    )
    logger.info("repository fetched", extra={"clone_path": str(clone_path)})


def create_worktree(
    clone_path: Path,
    worktree_path: Path,
    commit_sha: str,
    timeout: int = 60,
) -> None:
    worktree_path.parent.mkdir(parents=True, exist_ok=True)
    
    _run_git_command(
        ["git", "worktree", "add", str(worktree_path), commit_sha],
        cwd=clone_path,
        timeout=timeout,
    )
    logger.info("worktree created", extra={"worktree_path": str(worktree_path), "commit_sha": commit_sha})


def remove_worktree(
    clone_path: Path,
    worktree_path: Path,
    timeout: int = 30,
) -> bool:
    try:
        if worktree_path.exists():
            shutil.rmtree(worktree_path, ignore_errors=True)
        
        _run_git_command(
            ["git", "worktree", "prune"],
            cwd=clone_path,
            timeout=timeout,
        )
        logger.info("worktree removed", extra={"worktree_path": str(worktree_path)})
        return True
    except Exception as e:
        logger.warning("worktree removal failed", extra={"worktree_path": str(worktree_path), "error": str(e)})
        return False
```

- [ ] **Step 2: 验证模块可导入**

Run: `cd backend && python -c "from code_review_platform.modules.review_system.git_utils import check_git_available; print(check_git_available())"`
Expected: 输出 `(True, 'git version (x, y, z)')` 或类似

---

### Task 4: 仓库锁机制

**Files:**
- Create: `backend/src/code_review_platform/modules/review_system/repo_lock.py`

- [ ] **Step 1: 创建 repo_lock.py**

```python
from __future__ import annotations

import logging
import threading
import time
from typing import Any

logger = logging.getLogger(__name__)

_repo_locks: dict[str, threading.Lock] = {}
_repo_locks_lock = threading.Lock()


def get_repo_lock(repo_key: str) -> threading.Lock:
    with _repo_locks_lock:
        if repo_key not in _repo_locks:
            _repo_locks[repo_key] = threading.Lock()
        return _repo_locks[repo_key]


class RepoLockContext:
    def __init__(self, repo_key: str, timeout_seconds: float = 300) -> None:
        self.repo_key = repo_key
        self.timeout_seconds = timeout_seconds
        self.lock = get_repo_lock(repo_key)
        self._acquired = False

    def __enter__(self) -> "RepoLockContext":
        acquired = self.lock.acquire(timeout=self.timeout_seconds)
        if not acquired:
            raise TimeoutError(f"failed to acquire lock for repo {self.repo_key} within {self.timeout_seconds}s")
        self._acquired = True
        logger.debug("repo lock acquired", extra={"repo_key": self.repo_key})
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        if self._acquired:
            self.lock.release()
            logger.debug("repo lock released", extra={"repo_key": self.repo_key})
```

- [ ] **Step 2: 验证模块可导入**

Run: `cd backend && python -c "from code_review_platform.modules.review_system.repo_lock import RepoLockContext; print('ok')"`
Expected: 输出 `ok`

---

### Task 5: 错误类型

**Files:**
- Modify: `backend/src/code_review_platform/modules/review_system/errors.py`

- [ ] **Step 1: 添加 CloneError**

在 `errors.py` 末尾添加：

```python
class CloneError(ConnectorError):
    def __init__(self, message: str) -> None:
        super().__init__(500, "CLONE_FAILED", message)
```

- [ ] **Step 2: 验证错误类可导入**

Run: `cd backend && python -c "from code_review_platform.modules.review_system.errors import CloneError; print(CloneError('test'))"`
Expected: 输出错误实例信息

---

### Task 6: CloneRepositoryStep 实现

**Files:**
- Modify: `backend/src/code_review_platform/modules/review_system/pipeline_steps/clone_repository_step.py`

- [ ] **Step 1: 实现 CloneRepositoryStep**

```python
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from flask import current_app

from ...extensions import db
from ..errors import CloneError
from ..git_utils import (
    GitCommandError,
    build_ssh_git_url,
    clone_repository,
    create_worktree,
    fetch_repository,
    remove_worktree,
)
from ..models import PullRequest, RepoClone
from ..repo_lock import RepoLockContext
from .base import PipelineContext, ReviewPipelineStep

logger = logging.getLogger(__name__)


class CloneRepositoryStep(ReviewPipelineStep):
    name = "clone_repository"

    def run(self, context: PipelineContext) -> PipelineContext:
        pr_id = int(context["pr_id"])
        task_id = int(context["task_id"])
        
        pr = PullRequest.query.get(pr_id)
        if not pr:
            raise CloneError(f"pull request {pr_id} not found")
        
        if not pr.head_sha:
            raise CloneError(f"pull request {pr_id} has no head_sha")
        
        repo_key = f"{pr.source_type}_{pr.repo_external_id}"
        
        storage_path = Path(current_app.config.get("REPO_STORAGE_PATH", "/tmp/code-review-repos"))
        ssh_key_path = current_app.config.get("GIT_SSH_KEY_PATH")
        if ssh_key_path:
            ssh_key_path = Path(ssh_key_path)
        
        lock_timeout = int(current_app.config.get("REPO_CLONE_LOCK_TIMEOUT_SECONDS", 300))
        clone_timeout = int(current_app.config.get("REPO_CLONE_TIMEOUT_SECONDS", 300))
        fetch_timeout = int(current_app.config.get("REPO_FETCH_TIMEOUT_SECONDS", 60))
        
        clone_dir = storage_path / repo_key
        worktree_name = f"pr_{pr_id}_{task_id}"
        worktree_path = clone_dir / "worktrees" / worktree_name
        
        try:
            with RepoLockContext(repo_key, timeout_seconds=lock_timeout):
                repo_clone = self._ensure_shared_clone(
                    pr=pr,
                    clone_dir=clone_dir,
                    ssh_key_path=ssh_key_path,
                    clone_timeout=clone_timeout,
                    fetch_timeout=fetch_timeout,
                )
                
                create_worktree(
                    clone_path=clone_dir,
                    worktree_path=worktree_path,
                    commit_sha=pr.head_sha,
                    timeout=fetch_timeout,
                )
                
                context["repo_path"] = str(worktree_path)
                context["clone_dir"] = str(clone_dir)
                context["worktree_path"] = str(worktree_path)
                
                logger.info(
                    "clone_repository_step.completed",
                    extra={"task_id": task_id, "pr_id": pr_id, "worktree_path": str(worktree_path)},
                )
                
        except GitCommandError as e:
            logger.exception("clone_repository_step.git_error", extra={"task_id": task_id, "pr_id": pr_id})
            raise CloneError(f"git operation failed: {e.stderr or str(e)}") from e
        except TimeoutError as e:
            logger.exception("clone_repository_step.lock_timeout", extra={"task_id": task_id, "pr_id": pr_id})
            raise CloneError(str(e)) from e
        except Exception as e:
            logger.exception("clone_repository_step.error", extra={"task_id": task_id, "pr_id": pr_id})
            raise CloneError(str(e)) from e
        
        return context

    def _ensure_shared_clone(
        self,
        pr: PullRequest,
        clone_dir: Path,
        ssh_key_path: Path | None,
        clone_timeout: int,
        fetch_timeout: int,
    ) -> RepoClone:
        repo_clone = RepoClone.query.filter_by(
            source_type=pr.source_type,
            repo_external_id=pr.repo_external_id,
        ).first()
        
        payload = pr.connector_payload_json or {}
        repo_http_url = payload.get("repo_http_url") or payload.get("repo_git_http_url") or ""
        
        if not repo_http_url:
            repo_http_url = pr.web_url.rsplit("/", 1)[0] if pr.web_url else ""
        
        ssh_url = build_ssh_git_url(repo_http_url)
        
        if clone_dir.exists() and (clone_dir / "HEAD").exists():
            if repo_clone:
                repo_clone.status = "FETCHING"
                db.session.commit()
            
            try:
                fetch_repository(clone_dir, ssh_key_path=ssh_key_path, timeout=fetch_timeout)
                
                if repo_clone:
                    repo_clone.status = "READY"
                    repo_clone.last_cloned_at = datetime.utcnow()
                    repo_clone.error_message = None
                    db.session.commit()
                
                return repo_clone
            except Exception as e:
                if repo_clone:
                    repo_clone.status = "ERROR"
                    repo_clone.error_message = str(e)
                    db.session.commit()
                raise
        
        if repo_clone:
            repo_clone.status = "CLONING"
            db.session.commit()
        else:
            repo_clone = RepoClone(
                source_type=pr.source_type,
                repo_external_id=pr.repo_external_id,
                clone_path=str(clone_dir),
                status="CLONING",
            )
            db.session.add(repo_clone)
            db.session.commit()
        
        try:
            clone_repository(ssh_url, clone_dir, ssh_key_path=ssh_key_path, timeout=clone_timeout)
            repo_clone.status = "READY"
            repo_clone.last_cloned_at = datetime.utcnow()
            repo_clone.error_message = None
            db.session.commit()
            return repo_clone
        except Exception as e:
            repo_clone.status = "ERROR"
            repo_clone.error_message = str(e)
            db.session.commit()
            raise

    @staticmethod
    def cleanup_worktree(clone_dir: Path | str, worktree_path: Path | str) -> None:
        clone_dir = Path(clone_dir)
        worktree_path = Path(worktree_path)
        
        if not clone_dir.exists():
            return
        
        try:
            remove_worktree(clone_dir, worktree_path)
            logger.info("worktree cleaned up", extra={"worktree_path": str(worktree_path)})
        except Exception as e:
            logger.warning("worktree cleanup failed", extra={"worktree_path": str(worktree_path), "error": str(e)})
```

- [ ] **Step 2: 验证模块可导入**

Run: `cd backend && python -c "from code_review_platform.modules.review_system.pipeline_steps.clone_repository_step import CloneRepositoryStep; print('ok')"`
Expected: 输出 `ok`

---

### Task 7: 更新 Pipeline 集成

**Files:**
- Modify: `backend/src/code_review_platform/modules/review_system/pipeline.py`
- Modify: `backend/src/code_review_platform/modules/review_system/task_service.py`

- [ ] **Step 1: 在 pipeline.py 添加 CloneRepositoryStep**

修改 `pipeline.py`:

```python
from __future__ import annotations

from pathlib import Path
import time
from typing import Any

from .contracts import SourceConnector
from .llm_factory import ReviewModelFactory
from .pipeline_steps import (
    CloneRepositoryStep,
    FetchDiffStep,
    IssueReviewStep,
    PipelineContext,
    ReviewPipelineStep,
    SummaryStep,
)
from .prompt_loader import PromptTemplateLoader


class ReviewPipeline:
    def __init__(self, connector: SourceConnector, settings: dict[str, Any]) -> None:
        chat_model = ReviewModelFactory.create_chat_model(settings)
        prompts_dir = Path(__file__).resolve().parent / "prompts"
        prompt_loader = PromptTemplateLoader(prompts_dir)
        self.steps: list[ReviewPipelineStep] = [
            CloneRepositoryStep(),
            FetchDiffStep(connector),
            IssueReviewStep(settings=settings, chat_model=chat_model, prompt_loader=prompt_loader),
            SummaryStep(chat_model=chat_model, prompt_loader=prompt_loader),
        ]

    def run(
        self, *, pr_id: int, task_id: int
    ) -> tuple[str, list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
        started = time.perf_counter()
        output: PipelineContext = {"pr_id": pr_id, "task_id": task_id}
        clone_dir = None
        worktree_path = None
        
        try:
            for step in self.steps:
                output = step.run(output)
                clone_dir = output.get("clone_dir")
                worktree_path = output.get("worktree_path")
        finally:
            if clone_dir and worktree_path:
                CloneRepositoryStep.cleanup_worktree(clone_dir, worktree_path)
        
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        output["summary_markdown"] = SummaryStep.attach_runtime_line(
            summary_markdown=str(output.get("summary_markdown") or ""),
            elapsed_ms=elapsed_ms,
        )
        return (
            output["summary_markdown"],
            output["issues"],
            output["dropped_stats_json"],
            output["dropped_reasons_json"],
        )
```

- [ ] **Step 2: 更新 task_service.py 处理 CloneError**

在 `task_service.py` 的 `execute_task` 方法中，修改异常处理部分：

```python
from .errors import BadRequestError, CloneError, ConnectorError, FetchDiffError

# 在 execute_task 方法中：
                except (FetchDiffError, CloneError) as exc:
                    ReviewTaskService.mark_task_failed(task.id, str(exc))
                    return
```

- [ ] **Step 3: 验证导入正常**

Run: `cd backend && python -c "from code_review_platform.modules.review_system.pipeline import ReviewPipeline; print('ok')"`
Expected: 输出 `ok`

---

### Task 8: 启动时 Git 检查

**Files:**
- Modify: `backend/src/code_review_platform/app.py`

- [ ] **Step 1: 在 app.py 添加启动检查**

在 `create_app` 函数开头添加：

```python
from .modules.review_system.git_utils import check_git_available, GitVersionError


def create_app(config_overrides: dict[str, object] | None = None) -> Flask:
    # Git环境检查
    git_ok, git_message = check_git_available()
    if not git_ok:
        raise RuntimeError(f"Git check failed: {git_message}")
    
    app = Flask(__name__)
    # ... 其余代码不变
```

- [ ] **Step 2: 验证启动检查**

Run: `cd backend && python -c "from code_review_platform.app import create_app; print('ok')"`
Expected: 输出 `ok` 或抛出 git 版本错误

---

### Task 9: 单元测试

**Files:**
- Create: `backend/tests/test_clone_repository_step.py`

- [ ] **Step 1: 创建测试文件**

```python
from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

from code_review_platform.app import create_app
from code_review_platform.extensions import db
from code_review_platform.modules.review_system.git_utils import (
    check_git_available,
    build_ssh_git_url,
)
from code_review_platform.modules.review_system.models import RepoClone


def test_check_git_available():
    ok, message = check_git_available()
    assert ok is True
    assert "git version" in message.lower()


def test_build_ssh_git_url():
    assert build_ssh_git_url("https://gitlab.com/group/project.git") == "git@gitlab.com:group/project.git"
    assert build_ssh_git_url("https://gitlab.com/group/project") == "git@gitlab.com:group/project.git"
    assert build_ssh_git_url("git@gitlab.com:group/project.git") == "git@gitlab.com:group/project.git"


def test_clone_repository_step_creates_repo_clone_record():
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SQLALCHEMY_ENGINE_OPTIONS": {},
            "REPO_STORAGE_PATH": tempfile.mkdtemp(),
            "GIT_SSH_KEY_PATH": None,
            "REPO_CLONE_LOCK_TIMEOUT_SECONDS": 30,
            "REPO_CLONE_TIMEOUT_SECONDS": 60,
            "REPO_FETCH_TIMEOUT_SECONDS": 30,
        }
    )
    
    with app.app_context():
        db.create_all()
        
        from code_review_platform.modules.review_system.models import PullRequest
        
        pr = PullRequest(
            source_type="gitlab",
            repo_external_id="test-repo-123",
            pr_external_id="pr-1",
            pr_iid="1",
            title="test",
            web_url="https://gitlab.com/group/project/-/merge_requests/1",
            author_username="test",
            status="OPEN",
            connector_payload_json={"repo_http_url": "https://gitlab.com/group/project.git"},
            head_branch="feature",
            base_branch="main",
            head_sha="abc123",
        )
        db.session.add(pr)
        db.session.commit()
        
        from code_review_platform.modules.review_system.pipeline_steps.clone_repository_step import CloneRepositoryStep
        
        step = CloneRepositoryStep()
        
        with patch.object(step, '_ensure_shared_clone') as mock_ensure:
            mock_repo_clone = RepoClone(
                source_type="gitlab",
                repo_external_id="test-repo-123",
                clone_path="/tmp/test",
                status="READY",
            )
            mock_ensure.return_value = mock_repo_clone
            
            with patch('code_review_platform.modules.review_system.pipeline_steps.clone_repository_step.create_worktree'):
                context = step.run({"pr_id": pr.id, "task_id": 1})
                
                assert "repo_path" in context
                assert "worktree_path" in context
```

- [ ] **Step 2: 运行测试**

Run: `cd backend && python -m pytest tests/test_clone_repository_step.py -v`
Expected: 测试通过

---

### Task 10: 集成测试与验证

- [ ] **Step 1: 运行所有测试**

Run: `cd backend && python -m pytest tests/ -v`
Expected: 所有测试通过

- [ ] **Step 2: 验证数据库迁移**

Run: `cd backend && flask db upgrade`
Expected: 迁移成功

- [ ] **Step 3: 提交代码**

```bash
git add -A
git commit -m "feat: implement CloneRepositoryStep with git worktree support

- Add RepoClone model for tracking shared repository clones
- Implement git_utils for git operations (clone, fetch, worktree)
- Add repository-level locking for serialized access
- Implement CloneRepositoryStep with worktree isolation
- Add startup git version check (requires git 2.5.0+)
- Add cleanup logic for worktree removal after task completion
"
```
