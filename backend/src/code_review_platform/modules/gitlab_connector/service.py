from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from datetime import datetime
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

from flask import current_app

from ...extensions import db
from ..project_management.models import Project
from ..review_system.contracts import ConnectorRegistry
from ..review_system.errors import (
    BadRequestError,
    ConnectorError,
    UnauthorizedError,
)
from ..review_system.models import PullRequest, ReviewTask
from ..review_system.statuses import ReviewTaskStatus
from ..review_system.task_service import ReviewTaskExecutor, ReviewTaskService

logger = logging.getLogger(__name__)
SUPPORTED_ACTIONS = {"open", "reopen", "update"}


class GitLabConnector:
    def __init__(self, *, api_base_url: str, access_token: str) -> None:
        self.api_base_url = api_base_url.rstrip("/")
        self.access_token = access_token

    def _get_pr(self, pr_id: int) -> PullRequest:
        pr = PullRequest.query.get(pr_id)
        if not pr:
            raise BadRequestError("pull request not found")
        return pr

    def _request_json(self, method: str, endpoint: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        request_body = None
        headers = {"PRIVATE-TOKEN": self.access_token}
        if payload is not None:
            request_body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

        request = Request(endpoint, method=method, data=request_body, headers=headers)
        try:
            with urlopen(request, timeout=20) as response:
                content = response.read().decode("utf-8")
                return json.loads(content) if content else {}
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            logger.warning(
                "gitlab connector http error",
                extra={"status_code": exc.code, "endpoint": endpoint, "body": body[:300]},
            )
            raise ConnectorError(exc.code, "GITLAB_HTTP_ERROR", f"GitLab API error: {exc.code}") from exc
        except URLError as exc:
            raise ConnectorError(502, "GITLAB_NETWORK_ERROR", str(exc)) from exc

    def get_pull_request_diff(self, pr_id: int) -> list[dict[str, Any]]:
        pr = self._get_pr(pr_id)
        endpoint = (
            f"{self.api_base_url}/projects/{quote(pr.repo_external_id, safe='')}/"
            f"merge_requests/{quote(pr.pr_iid, safe='')}/changes"
        )
        response = self._request_json("GET", endpoint)
        changes = response.get("changes") or []
        files: list[dict[str, Any]] = []
        for change in changes:
            old_path = str(change.get("old_path") or "")
            new_path = str(change.get("new_path") or "")
            filename = new_path or old_path
            if not filename:
                continue

            deleted = bool(change.get("deleted_file"))
            new_file = bool(change.get("new_file"))
            renamed = bool(change.get("renamed_file"))
            if renamed:
                status = "RENAMED"
            elif deleted:
                status = "DELETED"
            elif new_file:
                status = "ADDED"
            else:
                status = "MODIFIED"

            diff_text = str(change.get("diff") or "")
            files.append(
                {
                    "filename": filename,
                    "status": status,
                    "additions": diff_text.count("\n+") + (1 if diff_text.startswith("+") else 0),
                    "deletions": diff_text.count("\n-") + (1 if diff_text.startswith("-") else 0),
                    "unified_diff": diff_text,
                    "is_raw": False,
                }
            )

        logger.info("connector diff fetched", extra={"pr_id": pr_id, "file_count": len(files)})
        return files

    def get_branch_files(self, pr_id: int, branch_role: str, filenames: list[str]) -> dict[str, Any]:
        pr = self._get_pr(pr_id)
        payload = pr.connector_payload_json or {}
        ref = payload.get("source_branch") or pr.head_branch if branch_role == "HEAD" else payload.get("target_branch") or pr.base_branch

        files: list[dict[str, Any]] = []
        missing_files: list[str] = []
        truncated_files: list[str] = []
        for filename in filenames[:100]:
            endpoint = (
                f"{self.api_base_url}/projects/{quote(pr.repo_external_id, safe='')}/repository/files/"
                f"{quote(filename, safe='')}/raw?ref={quote(str(ref), safe='')}"
            )
            try:
                request = Request(endpoint, method="GET", headers={"PRIVATE-TOKEN": self.access_token})
                with urlopen(request, timeout=15) as response:
                    content = response.read()
                    if len(content) > 1024 * 1024:
                        truncated_files.append(filename)
                        content = content[: 1024 * 1024]
                    files.append({"filename": filename, "content": content.decode("utf-8", errors="replace"), "encoding": "utf-8"})
            except HTTPError as exc:
                if exc.code == 404:
                    missing_files.append(filename)
                    continue
                raise

        return {"files": files, "missing_files": missing_files, "truncated_files": truncated_files}

    def report_review_result(self, pr_id: int, task_id: int, summary_markdown: str, issues: list[dict[str, Any]]) -> dict[str, Any]:
        pr = self._get_pr(pr_id)
        endpoint = (
            f"{self.api_base_url}/projects/{quote(pr.repo_external_id, safe='')}/"
            f"merge_requests/{quote(pr.pr_iid, safe='')}/notes"
        )
        body = f"\n{summary_markdown}\n\nStructured issues: {len(issues)}"
        response = self._request_json("POST", endpoint, payload={"body": body})
        return {"external_comment_id": str(response.get("id") or ""), "reported_at": datetime.now().isoformat()}

    def build_clone_url(self, pr_id: int) -> str:
        """Build authenticated clone URL for the repository (supports HTTP/HTTPS)."""
        pr = self._get_pr(pr_id)
        web_url = pr.web_url or ""
        parsed = urlparse(web_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise BadRequestError(f"Cannot extract repo URL from: {web_url}")

        path_parts = [segment for segment in (parsed.path or "").split("/") if segment]
        repo_parts: list[str] | None = None
        for index, segment in enumerate(path_parts):
            if segment != "merge_requests":
                continue
            if index >= 1 and path_parts[index - 1] == "-":
                repo_parts = path_parts[: index - 1]
            else:
                repo_parts = path_parts[:index]
            break

        if repo_parts:
            repo_path = "/" + "/".join(repo_parts)
        else:
            # Fallback for URLs that are already repository URLs.
            repo_path = (parsed.path or "").rstrip("/")
            if repo_path.endswith(".git"):
                repo_path = repo_path[:-4]
            if not repo_path:
                raise BadRequestError(f"Cannot extract repo URL from: {web_url}")

        repo_url = f"{parsed.scheme}://{parsed.netloc}{repo_path}"
        if not repo_url.endswith(".git"):
            repo_url += ".git"

        repo_parsed = urlparse(repo_url)
        authenticated_url = (
            f"{repo_parsed.scheme}://oauth2:{self.access_token}@"
            f"{repo_parsed.netloc}{repo_parsed.path}"
        )
        return authenticated_url


class GitLabWebhookService:
    @staticmethod
    def _pick_sha(*candidates: Any) -> str | None:
        for value in candidates:
            text = str(value or "").strip()
            if text:
                return text
        return None

    @staticmethod
    def _is_target_branch_enabled(project_id: int, target_branch: str) -> bool:
        project = Project.query.get(project_id)
        if not project:
            return False
        raw = (project.target_branches or "").strip()
        if not raw:
            return True
        allowed = {item.strip().lower() for item in raw.split(",") if item.strip()}
        return str(target_branch or "").strip().lower() in allowed

    @staticmethod
    def _canonical_repo_identity(url: Any) -> str | None:
        if not isinstance(url, str) or not url.strip():
            return None
        parsed = urlparse(url.strip())
        if not parsed.netloc:
            return None
        path = (parsed.path or "").strip().strip("/")
        if not path:
            return None
        if path.lower().endswith(".git"):
            path = path[:-4]
        return f"{parsed.netloc.lower()}/{path.lower()}"

    @staticmethod
    def _resolve_project_id(event: dict[str, Any]) -> int | None:
        candidate_urls = [
            event.get("repo_http_url"),
            event.get("repo_git_http_url"),
        ]
        for repo_url in candidate_urls:
            if not repo_url:
                continue
            exact_match = (
                Project.query.filter(
                    Project.deleted_at.is_(None),
                    Project.repo_url == repo_url,
                )
                .order_by(Project.id.asc())
                .first()
            )
            if exact_match:
                return exact_match.id

        target_identity = None
        for repo_url in candidate_urls:
            target_identity = GitLabWebhookService._canonical_repo_identity(repo_url)
            if target_identity:
                break
        if not target_identity:
            return None

        candidates = (
            Project.query.filter(Project.deleted_at.is_(None))
            .order_by(Project.id.asc())
            .all()
        )
        for project in candidates:
            if GitLabWebhookService._canonical_repo_identity(project.repo_url) == target_identity:
                return project.id
        return None

    @staticmethod
    def _build_event_id(raw_body: str, headers: dict[str, str]) -> str:
        header_event_id = headers.get("X-Gitlab-Event-UUID", "").strip()
        if header_event_id:
            return header_event_id
        return hashlib.sha256(raw_body.encode("utf-8")).hexdigest()

    @staticmethod
    def _normalize_event(payload: dict[str, Any], raw_body: str, headers: dict[str, str]) -> dict[str, Any]:
        if payload.get("object_kind") != "merge_request":
            raise BadRequestError("object_kind must be merge_request")

        project = payload.get("project") or {}
        attributes = payload.get("object_attributes") or {}
        user = payload.get("user") or {}

        action = str(attributes.get("action") or "").strip().lower()
        if action not in SUPPORTED_ACTIONS:
            logger.info("gitlab webhook action ignored", extra={"action": action or "unknown"})
            return {"ignored": True, "reason": f"unsupported action: {action or 'unknown'}"}

        repo_external_id = str(project.get("id") or "").strip()
        pr_external_id = str(attributes.get("id") or "").strip()
        pr_iid = str(attributes.get("iid") or "").strip()
        if not repo_external_id or not pr_external_id or not pr_iid:
            raise BadRequestError("missing required merge_request/project identifiers")

        last_commit = attributes.get("last_commit") or {}
        last_commit_sha = str(last_commit.get("id") or attributes.get("last_commit_sha") or "")
        now_iso = datetime.now().isoformat()
        event_id = GitLabWebhookService._build_event_id(raw_body, headers)

        connector_payload_json = {
            "schema_version": 1,
            "description": attributes.get("description") or "",
            "source_branch": attributes.get("source_branch") or "",
            "target_branch": attributes.get("target_branch") or "",
            "commits": payload.get("commits") or [],
            "changed_files": payload.get("changes") or {},
            "diff_refs": attributes.get("diff_refs") or {},
            "action": action,
        }

        diff_refs = attributes.get("diff_refs") or {}
        changes = payload.get("changes") or {}
        changes_diff_refs = changes.get("diff_refs") if isinstance(changes, dict) else {}
        current_diff_refs = (
            changes_diff_refs.get("current")
            if isinstance(changes_diff_refs, dict)
            else {}
        )
        previous_diff_refs = (
            changes_diff_refs.get("previous")
            if isinstance(changes_diff_refs, dict)
            else {}
        )

        head_sha = GitLabWebhookService._pick_sha(
            diff_refs.get("head_sha"),
            current_diff_refs.get("head_sha"),
            previous_diff_refs.get("head_sha"),
            last_commit.get("id"),
            attributes.get("last_commit_sha"),
        )
        base_sha = GitLabWebhookService._pick_sha(
            diff_refs.get("base_sha"),
            current_diff_refs.get("base_sha"),
            previous_diff_refs.get("base_sha"),
            diff_refs.get("start_sha"),
            current_diff_refs.get("start_sha"),
            previous_diff_refs.get("start_sha"),
        )

        return {
            "event_id": event_id,
            "event_time": now_iso,
            "source_type": "gitlab",
            "repo_external_id": repo_external_id,
            "repo_path": str(project.get("path_with_namespace") or ""),
            "repo_http_url": str(project.get("web_url") or ""),
            "repo_git_http_url": str(project.get("git_http_url") or ""),
            "pr_external_id": pr_external_id,
            "pr_iid": pr_iid,
            "title": str(attributes.get("title") or ""),
            "description": str(attributes.get("description") or ""),
            "web_url": str(attributes.get("url") or ""),
            "author_username": str(user.get("username") or attributes.get("last_commit", {}).get("author", {}).get("name") or "unknown"),
            "head_branch": str(attributes.get("source_branch") or ""),
            "base_branch": str(attributes.get("target_branch") or ""),
            "head_sha": head_sha,
            "base_sha": base_sha,
            "idempotency_key": "|".join(["gitlab", repo_external_id, pr_external_id, action, last_commit_sha]),
            "connector_payload_json": connector_payload_json,
        }

    @staticmethod
    def _upsert_pull_request(event: dict[str, Any]) -> PullRequest:
        record = PullRequest.query.filter_by(source_type=event["source_type"], repo_external_id=event["repo_external_id"], pr_external_id=event["pr_external_id"]).first()
        created = record is None
        if created:
            record = PullRequest(source_type=event["source_type"], repo_external_id=event["repo_external_id"], pr_external_id=event["pr_external_id"])
            db.session.add(record)

        record.pr_iid = event["pr_iid"]
        record.title = event["title"]
        record.web_url = event["web_url"]
        record.author_username = event["author_username"]
        record.status = "OPEN"
        record.head_branch = event.get("head_branch") or ""
        record.base_branch = event.get("base_branch") or ""
        incoming_head_sha = event.get("head_sha")
        if incoming_head_sha:
            record.head_sha = str(incoming_head_sha)
        elif created and not record.head_sha:
            # Keep nullable for compatibility, but never erase an existing SHA on updates.
            record.head_sha = None

        incoming_base_sha = event.get("base_sha")
        if incoming_base_sha:
            record.base_sha = str(incoming_base_sha)
        elif created and not record.base_sha:
            record.base_sha = None
        record.connector_payload_json = event["connector_payload_json"]
        db.session.flush()

        logger.info("pull request upserted", extra={"pr_id": record.id, "pr_created": created})
        return record

    @staticmethod
    def persist_event(event: dict[str, Any]) -> tuple[PullRequest, ReviewTask, bool]:
        project_id = event.get("project_id")
        if project_id is None:
            project_id = GitLabWebhookService._resolve_project_id(event)
        event["project_id"] = project_id
        pr_record = GitLabWebhookService._upsert_pull_request(event)
        pr_record.project_id = project_id
        if project_id is None:
            logger.warning(
                "project match not found for webhook repo",
                extra={
                    "repo_http_url": event.get("repo_http_url"),
                    "repo_git_http_url": event.get("repo_git_http_url"),
                },
            )
        existing_task = ReviewTask.query.filter_by(idempotency_key=event["idempotency_key"]).first()
        if existing_task:
            logger.info("review task deduplicated", extra={"task_id": existing_task.id, "pr_id": pr_record.id})
            return pr_record, existing_task, False

        task = ReviewTask(
            pr_id=pr_record.id,
            status=ReviewTaskStatus.WAITING,
            payload_json=event,
            idempotency_key=event["idempotency_key"],
        )
        db.session.add(task)
        db.session.flush()
        logger.info("review task created", extra={"task_id": task.id, "pr_id": pr_record.id, "status": task.status})
        return pr_record, task, True

    @staticmethod
    def handle_webhook(headers: dict[str, str], payload: dict[str, Any], raw_body: str) -> dict[str, Any]:
        started = time.perf_counter()
        logger.info("gitlab webhook received", extra={"gitlab_event": headers.get("X-Gitlab-Event", ""), "content_length": len(raw_body)})

        webhook_token = current_app.config.get("GITLAB_WEBHOOK_TOKEN", "")
        if not webhook_token or headers.get("X-Gitlab-Token") != webhook_token:
            logger.warning("gitlab webhook token validation failed")
            raise UnauthorizedError()

        if headers.get("X-Gitlab-Event") != "Merge Request Hook":
            logger.info("gitlab webhook ignored by event type", extra={"gitlab_event": headers.get("X-Gitlab-Event", "")})
            return {"status": "ignored", "reason": "unsupported event"}

        if not isinstance(payload, dict):
            raise BadRequestError("invalid json payload")

        normalized_event = GitLabWebhookService._normalize_event(payload, raw_body, headers)
        if normalized_event.get("ignored"):
            return {"status": "ignored", "reason": normalized_event["reason"]}
        project_id = GitLabWebhookService._resolve_project_id(normalized_event)
        normalized_event["project_id"] = project_id
        if project_id is not None:
            target_branch = str(normalized_event.get("base_branch") or "")
            if not GitLabWebhookService._is_target_branch_enabled(project_id, target_branch):
                logger.info(
                    "gitlab webhook ignored by target branch filter",
                    extra={"project_id": project_id, "target_branch": target_branch},
                )
                return {"status": "ignored", "reason": "target branch is not enabled"}

        try:
            pr_record, task, created = GitLabWebhookService.persist_event(normalized_event)
            db.session.commit()
        except Exception:  # noqa: BLE001
            db.session.rollback()
            logger.exception("gitlab webhook persistence failed")
            raise

        intake_ms = int((time.perf_counter() - started) * 1000)
        return {
            "status": "accepted",
            "taskCreated": created,
            "pullRequestId": pr_record.id,
            "projectId": pr_record.project_id,
            "taskId": task.id,
            "intakeMs": intake_ms,
        }


class GitLabReviewReporter:
    def __init__(self, *, api_base_url: str, access_token: str) -> None:
        self.api_base_url = api_base_url.rstrip("/")
        self.access_token = access_token

    def _post_note(self, repo_external_id: str, pr_iid: str, body: str) -> dict[str, Any]:
        endpoint = (
            f"{self.api_base_url}/projects/{quote(repo_external_id, safe='')}/"
            f"merge_requests/{quote(pr_iid, safe='')}/notes"
        )
        payload = json.dumps({"body": body}).encode("utf-8")
        request = Request(
            endpoint,
            method="POST",
            data=payload,
            headers={"Content-Type": "application/json", "PRIVATE-TOKEN": self.access_token},
        )
        with urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))

    def report_review_result(self, task: ReviewTask) -> dict[str, Any]:
        if task.reported_at is not None:
            return {"external_comment_id": task.external_comment_id or "", "reported_at": task.reported_at.isoformat()}

        payload = task.payload_json or {}
        markdown = task.result_markdown or task.summary_markdown or ""
        repo_external_id = str(payload.get("repo_external_id") or "")
        pr_iid = str(payload.get("pr_iid") or "")
        if not repo_external_id or not pr_iid:
            raise BadRequestError("missing repo/pr identifiers for report")

        body = f"## Code Review (Mock)\n\nTask: `{task.id}`\n\n{markdown}"
        response = self._post_note(repo_external_id, pr_iid, body)
        now = datetime.now()
        task.reported_at = now
        task.external_comment_id = str(response.get("id") or "") or None
        task.report_fingerprint = f"task:{task.id}"
        db.session.commit()
        return {"external_comment_id": task.external_comment_id or "", "reported_at": now.isoformat()}
