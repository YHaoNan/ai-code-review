from __future__ import annotations

import json
import logging
import math
import re
from collections import Counter
from io import StringIO
from pathlib import Path
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableLambda

from ..config_management.models import IssueCategory, SeverityLevel
from ..project_management.models import Project
from ..utils.badge import build_review_badges
from .contracts import SourceConnector
from .errors import FetchDiffError
from .llm_factory import ReviewModelFactory
from .models import PullRequest
from .prompt_loader import PromptTemplateLoader

try:
    from unidiff import PatchSet
except Exception:  # noqa: BLE001
    PatchSet = None

logger = logging.getLogger(__name__)


@dataclass
class ReviewIssuePayload:
    filename: str
    start_line: int | None
    end_line: int | None
    category_id: int
    severity_id: int
    description: str
    suggestion: str
    source_slice_index: int | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "filename": self.filename,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "category_id": self.category_id,
            "severity_id": self.severity_id,
            "description": self.description,
            "suggestion": self.suggestion,
            "source_slice_index": self.source_slice_index,
        }


"""
代码评审Pipeline

代码评审工作被抽象成一个流水线，流水线上有若干节点，每一个节点会修改公共上下文，如：

1. fetchDiff: 初始化上下文，并从仓库源拉取PR中的diff，放入上下文中
2. issueReview: 从上下文中获取文件，逐个文件进行代码评审
3. summary: 对代码评审中发现的issue进行总结，并调用仓库源进行总结报告（如提交评论）
"""
class ReviewPipeline:
    def __init__(self, connector: SourceConnector, settings: dict[str, Any]) -> None:
        self.connector = connector
        self.settings = settings
        self.chat_model = ReviewModelFactory.create_chat_model(settings)
        prompts_dir = Path(__file__).resolve().parent / "prompts"
        self.prompt_loader = PromptTemplateLoader(prompts_dir)
        self._taxonomy_cache: dict[str, Any] | None = None

    def run(
        self, *, pr_id: int, task_id: int
    ) -> tuple[str, list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
        started = time.perf_counter()
        chain = (
            RunnableLambda(self._node_fetch_diff)
            | RunnableLambda(self._node_issue_review)
            | RunnableLambda(self._node_summary)
        )
        output = chain.invoke({"pr_id": pr_id, "task_id": task_id})
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        output["summary_markdown"] = self._attach_runtime_line(
            summary_markdown=str(output.get("summary_markdown") or ""),
            elapsed_ms=elapsed_ms,
        )
        return (
            output["summary_markdown"],
            output["issues"],
            output["dropped_stats_json"],
            output["dropped_reasons_json"],
        )

    def _node_fetch_diff(self, data: dict[str, Any]) -> dict[str, Any]:
        pr_id = int(data["pr_id"])
        task_id = int(data["task_id"])
        files = self._fetch_diff(pr_id=pr_id, task_id=task_id)
        return {"pr_id": pr_id, "task_id": task_id, "files": files}

    def _node_issue_review(self, data: dict[str, Any]) -> dict[str, Any]:
        pr_id = int(data["pr_id"])
        task_id = int(data["task_id"])
        files = list(data["files"])
        taxonomy = self._load_taxonomy(task_id)
        file_exclude_patterns = self._load_project_file_exclude_patterns(pr_id=pr_id)
        issues, dropped_stats, dropped_reasons = self._issue_review(
            task_id=task_id,
            files=files,
            categories=taxonomy["categories"],
            severities=taxonomy["severities"],
            file_exclude_patterns=file_exclude_patterns,
        )
        return {
            "pr_id": pr_id,
            "task_id": task_id,
            "files": files,
            "issues": issues,
            "dropped_stats_json": dropped_stats,
            "dropped_reasons_json": dropped_reasons,
            "category_map": taxonomy["category_map"],
            "severity_map": taxonomy["severity_map"],
            "category_color_map": taxonomy["category_color_map"],
            "severity_color_map": taxonomy["severity_color_map"],
        }

    def _node_summary(self, data: dict[str, Any]) -> dict[str, Any]:
        pr_id = int(data["pr_id"])
        task_id = int(data["task_id"])
        issues = list(data["issues"])
        dropped_reasons = dict(data["dropped_reasons_json"])
        files = list(data.get("files") or [])
        category_map = dict(data.get("category_map") or {})
        severity_map = dict(data.get("severity_map") or {})
        category_color_map = dict(data.get("category_color_map") or {})
        severity_color_map = dict(data.get("severity_color_map") or {})
        summary_markdown = self._summary(
            pr_id=pr_id,
            task_id=task_id,
            files=files,
            issues=issues,
            dropped_reasons=dropped_reasons,
            category_map=category_map,
            severity_map=severity_map,
            category_color_map=category_color_map,
            severity_color_map=severity_color_map,
        )
        data["summary_markdown"] = summary_markdown
        return data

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

    def _issue_review(
        self,
        *,
        task_id: int,
        files: list[dict[str, Any]],
        categories: list[dict[str, Any]],
        severities: list[dict[str, Any]],
        file_exclude_patterns: list[re.Pattern[str]],
    ) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
        logger.info("chain.issueReview.start", extra={"task_id": task_id, "input_files": len(files)})
        max_file_issue = int(self.settings.get("MAX_FILE_ISSUE", 10))
        max_pr_issue = int(self.settings.get("MAX_PR_ISSUE", 200))
        max_file_slice = int(self.settings.get("MAX_FILE_SLICE", 4))
        max_context_tokens = int(self.settings.get("REVIEW_MODEL_MAX_CONTEXT_TOKENS", 128000))
        context_ratio = float(self.settings.get("MODEL_CONTEXT_SAFE_RATIO", 0.8))
        max_concurrent_review = int(self.settings.get("MAX_CONCURRENT_REVIEW", 10))

        fixed_tokens = 1200
        available_tokens = max(100, math.floor(max_context_tokens * context_ratio) - fixed_tokens)

        issues: list[dict[str, Any]] = []
        dropped_stats = {"file_slice_dropped_count": 0, "file_issue_overflow_count": 0}
        dropped_reasons: dict[str, Any] = {
            "file_slice_dropped": [],
            "file_issue_overflow": [],
            "pr_issue_limit_reached": False,
            "file_review_failed": [],
        }

        reviewable_files: list[dict[str, Any]] = []
        for file in files:
            status = str(file.get("status") or "")
            file_path = str(file.get("filename") or "")
            if status == "DELETED" or bool(file.get("is_raw")):
                logger.info(
                    "chain.issueReview.file.skipped",
                    extra={"task_id": task_id, "file_path": file_path, "reason": status or "RAW_FILE"},
                )
                continue
            if self._is_document_file(file_path):
                logger.info(
                    "chain.issueReview.file.skipped",
                    extra={"task_id": task_id, "file_path": file_path, "reason": "DOCUMENT_FILE"},
                )
                continue
            if any(pattern.search(file_path) for pattern in file_exclude_patterns):
                logger.info(
                    "chain.issueReview.file.skipped",
                    extra={
                        "task_id": task_id,
                        "file_path": file_path,
                        "reason": "PROJECT_FILE_EXCLUDE_PATTERN",
                    },
                )
                continue
            reviewable_files.append(file)

        failed_file_count = 0
        with ThreadPoolExecutor(
            max_workers=max(1, max_concurrent_review), thread_name_prefix="review-file"
        ) as pool:
            futures = {
                pool.submit(
                    self._review_single_file,
                    task_id,
                    file,
                    available_tokens,
                    max_file_slice,
                    max_file_issue,
                    categories,
                    severities,
                ): str(file.get("filename") or "unknown")
                for file in reviewable_files
            }
            for future in as_completed(futures):
                filename = futures[future]
                try:
                    _filename, file_issues, file_dropped = future.result()
                except Exception as exc:  # noqa: BLE001
                    failed_file_count += 1
                    dropped_reasons["file_review_failed"].append(
                        {"filename": filename, "reason": str(exc)}
                    )
                    logger.exception(
                        "chain.issueReview.file.failed",
                        extra={"task_id": task_id, "file_path": filename},
                    )
                    continue
                dropped_stats["file_slice_dropped_count"] += int(file_dropped["slice_dropped"])
                dropped_stats["file_issue_overflow_count"] += int(file_dropped["issue_overflow"])
                dropped_reasons["file_slice_dropped"].extend(file_dropped["slice_reasons"])
                dropped_reasons["file_issue_overflow"].extend(file_dropped["overflow_reasons"])

                if dropped_reasons["pr_issue_limit_reached"]:
                    continue
                for issue in file_issues:
                    if len(issues) >= max_pr_issue:
                        dropped_reasons["pr_issue_limit_reached"] = True
                        logger.warning(
                            "chain.issueReview.pr_issue_limit_reached",
                            extra={
                                "task_id": task_id,
                                "file_path": _filename,
                                "max_pr_issue": max_pr_issue,
                            },
                        )
                        break
                    issues.append(issue)

        if reviewable_files and (failed_file_count / len(reviewable_files)) > 0.5:
            raise RuntimeError(
                f"file review failure ratio exceeded 50% ({failed_file_count}/{len(reviewable_files)})"
            )

        logger.info(
            "chain.issueReview.done",
            extra={
                "task_id": task_id,
                "issue_count": len(issues),
                "slice_dropped": dropped_stats["file_slice_dropped_count"],
                "file_issue_overflow": dropped_stats["file_issue_overflow_count"],
                "pr_issue_limit_reached": dropped_reasons["pr_issue_limit_reached"],
            },
        )
        return issues, dropped_stats, dropped_reasons

    def _review_single_file(
        self,
        task_id: int,
        file: dict[str, Any],
        available_tokens: int,
        max_file_slice: int,
        max_file_issue: int,
        categories: list[dict[str, Any]],
        severities: list[dict[str, Any]],
    ) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
        unified_diff = str(file.get("unified_diff") or "")
        filename = str(file.get("filename") or "unknown")
        slices = self._build_slices(unified_diff, available_tokens)
        slice_reasons: list[dict[str, Any]] = []
        if len(slices) > max_file_slice:
            for idx in range(max_file_slice, len(slices)):
                slice_reasons.append(
                    {"filename": filename, "slice_index": idx, "reason": "MAX_FILE_SLICE"}
                )
            slices = slices[:max_file_slice]

        file_issues: list[dict[str, Any]] = []
        overflow_reasons: list[dict[str, Any]] = []
        for slice_index, slice_text in enumerate(slices):
            for issue in self._analyze_slice(
                task_id=task_id,
                filename=filename,
                diff_slice=slice_text,
                slice_index=slice_index,
                categories=categories,
                severities=severities,
            ):
                if len(file_issues) >= max_file_issue:
                    overflow_reasons.append(
                        {
                            "filename": filename,
                            "slice_index": slice_index,
                            "reason": "MAX_FILE_ISSUE",
                        }
                    )
                    break
                file_issues.append(issue.to_dict())
            if len(file_issues) >= max_file_issue:
                break

        return (
            filename,
            file_issues,
            {
                "slice_dropped": len(slice_reasons),
                "issue_overflow": len(overflow_reasons),
                "slice_reasons": slice_reasons,
                "overflow_reasons": overflow_reasons,
            },
        )

    @staticmethod
    def _build_slices(diff_text: str, available_tokens: int) -> list[str]:
        if not diff_text:
            return [""]
        estimated_tokens = max(1, len(diff_text) // 4)
        if estimated_tokens <= available_tokens:
            return [diff_text]

        lines = diff_text.splitlines()
        lines_per_slice = max(20, available_tokens // 8)
        overlap = 5
        slices: list[str] = []
        start = 0
        while start < len(lines):
            end = min(len(lines), start + lines_per_slice)
            slices.append("\n".join(lines[start:end]))
            if end == len(lines):
                break
            start = max(0, end - overlap)
        return slices

    def _analyze_slice(
        self,
        *,
        task_id: int,
        filename: str,
        diff_slice: str,
        slice_index: int,
        categories: list[dict[str, Any]],
        severities: list[dict[str, Any]],
    ) -> list[ReviewIssuePayload]:
        if not diff_slice.strip():
            return []

        prompt = self.prompt_loader.render(
            "analyze_slice.md",
            {
                "问题分类": json.dumps(categories, ensure_ascii=False),
                "严重性评级": json.dumps(severities, ensure_ascii=False),
            },
        )
        prompt = f"{prompt}\n\n# 文件信息\n文件路径: {filename}\n切片序号: {slice_index}\n\n# 代码差异\n{diff_slice}"

        payload = self._invoke_json(
            task_id=task_id,
            node="issueReview",
            extra={"file_path": filename, "slice_index": slice_index},
            messages=[SystemMessage(content="严格按用户提示执行并仅返回 JSON。"), HumanMessage(content=prompt)],
            expected="list",
        )
        if not isinstance(payload, list):
            return []

        issues: list[ReviewIssuePayload] = []
        for row in payload:
            if not isinstance(row, dict):
                continue
            issues.append(
                ReviewIssuePayload(
                    filename=filename,
                    start_line=self._safe_int(row.get("start_line")),
                    end_line=self._safe_int(row.get("end_line")),
                    category_id=self._safe_int(row.get("category_id"), default=1) or 1,
                    severity_id=self._safe_int(row.get("severity_id"), default=3) or 3,
                    description=str(row.get("description") or "").strip(),
                    suggestion=str(row.get("suggestion") or "").strip(),
                    source_slice_index=slice_index,
                )
            )
        return [i for i in issues if i.description and i.suggestion]

    def _summary(
        self,
        *,
        pr_id: int,
        task_id: int,
        files: list[dict[str, Any]],
        issues: list[dict[str, Any]],
        dropped_reasons: dict[str, Any],
        category_map: dict[int, str],
        severity_map: dict[int, str],
        category_color_map: dict[int, str],
        severity_color_map: dict[int, str],
    ) -> str:
        logger.info("chain.summary.start", extra={"task_id": task_id, "issue_count": len(issues)})
        enriched: list[dict[str, Any]] = []
        for idx, issue in enumerate(issues, start=1):
            category_id = self._safe_int(issue.get("category_id"), default=0) or 0
            severity_id = self._safe_int(issue.get("severity_id"), default=0) or 0
            enriched.append(
                {
                    "id": idx,
                    **issue,
                    "category_name": category_map.get(category_id, f"未知分类({category_id})"),
                    "severity_name": severity_map.get(severity_id, f"未知级别({severity_id})"),
                    "category_color": category_color_map.get(category_id, "#7D8599"),
                    "severity_color": severity_color_map.get(severity_id, "#7D8599"),
                }
            )

        prompt = self.prompt_loader.render(
            "summary.md",
            {"问题列表": json.dumps(enriched, ensure_ascii=False)},
        )
        if dropped_reasons.get("pr_issue_limit_reached"):
            prompt += "\n\n# 附加信息\n已达到 PR 问题上限，后续文件未继续评审。"

        summary_payload = self._invoke_json(
            task_id=task_id,
            node="summary",
            extra={"issue_count": len(issues)},
            messages=[SystemMessage(content="严格按用户提示输出 JSON。"), HumanMessage(content=prompt)],
            expected="object",
        )
        if isinstance(summary_payload, dict):
            total_summary = str(summary_payload.get("total_summary") or "").strip()
            similary_issues = summary_payload.get("similary_issues")
            if similary_issues is None:
                similary_issues = summary_payload.get("similar_issues")
            if not isinstance(similary_issues, list):
                similary_issues = []
        else:
            total_summary = ""
            similary_issues = []

        if not total_summary:
            total_summary = "本次提交整体质量稳定，建议优先修复以下问题。"
        summary = self._build_summary_markdown(
            pr_id=pr_id,
            total_summary=total_summary,
            similary_issues=similary_issues,
            issues=enriched,
            files=files,
            dropped_reasons=dropped_reasons,
        )
        logger.info("chain.summary.done", extra={"task_id": task_id, "issue_count": len(issues)})
        return summary

    def _build_summary_markdown(
        self,
        *,
        pr_id: int,
        total_summary: str,
        similary_issues: list[dict[str, Any]],
        issues: list[dict[str, Any]],
        files: list[dict[str, Any]],
        dropped_reasons: dict[str, Any],
    ) -> str:
        issue_by_id = {int(row["id"]): row for row in issues if "id" in row}
        category_counts = Counter(row.get("category_name") or "未知分类" for row in issues)
        severity_counts = Counter(row.get("severity_name") or "未知级别" for row in issues)
        diff_by_file = {
            str(item.get("filename") or ""): str(item.get("unified_diff") or "")
            for item in files
            if item.get("filename")
        }
        badge_list = build_review_badges(success=True)

        lines: list[str] = [
            "## 🤖 AI Code Review",
            "",
            badge_list,
            "",
            f"> {total_summary}",
            "",
            f"本次提交发现问题：{len(issues)}个",
            "",
            "其中：",
            "",
            ("，".join(f"{name}类问题：{count}个" for name, count in category_counts.items()) if category_counts else "问题类型：无"),
            "",
            ("，".join(f"{name}问题：{count}个" for name, count in severity_counts.items()) if severity_counts else "严重性：无"),
            "",
        ]

        if not similary_issues:
            lines.extend(["## 其它问题", "", "> 未生成聚类结果，建议人工复核本次 issue 列表。", ""])

        for cluster in similary_issues:
            if not isinstance(cluster, dict):
                continue
            title = str(cluster.get("title") or "其它问题").strip() or "其它问题"
            description = str(cluster.get("description") or "建议结合以下问题逐项修复。").strip()
            matched = cluster.get("matched_issues")
            matched_ids = [self._safe_int(x) for x in matched] if isinstance(matched, list) else []
            matched_ids = [int(x) for x in matched_ids if isinstance(x, int) and int(x) > 0]
            # Keep first occurrence only to avoid duplicate issue rendering.
            dedup: list[int] = []
            seen_ids: set[int] = set()
            for m in matched_ids:
                if m in seen_ids:
                    continue
                seen_ids.add(m)
                dedup.append(m)
            matched_ids = dedup
            lines.extend([f"## {title}", "", f"> {description}", ""])

            typical_issue = issue_by_id.get(matched_ids[0]) if matched_ids else None
            if typical_issue:
                file_path = str(typical_issue.get("filename") or "unknown")
                start_line = self._safe_int(typical_issue.get("start_line"))
                end_line = self._safe_int(typical_issue.get("end_line"))
                typical_description = str(typical_issue.get("description") or "").strip()
                typical_diff = self._extract_typical_diff(
                    file_path=file_path,
                    unified_diff=diff_by_file.get(file_path),
                    start_line=start_line,
                    end_line=end_line,
                )
                lines.extend(["典型代码：", "```diff", typical_diff, "```"])
                if typical_description:
                    lines.extend([f"问题描述：{typical_description}"])
                lines.append("")

            lines.extend(["同类问题列表：", ""])

            for issue_id in matched_ids:
                issue = issue_by_id.get(issue_id)
                if issue is None:
                    continue
                file_path = str(issue.get("filename") or "unknown")
                start_line = self._safe_int(issue.get("start_line"))
                end_line = self._safe_int(issue.get("end_line"))
                severity = str(issue.get("severity_name") or "未知级别")
                category = str(issue.get("category_name") or "未知分类")
                severity_color = str(issue.get("severity_color") or "#7D8599")
                category_color = str(issue.get("category_color") or "#7D8599")
                location = self._format_location(file_path, start_line, end_line)
                issue_description = str(issue.get("description") or "").strip()
                lines.append(
                    "- "
                    f"{self._render_color_badge(severity, severity_color)} "
                    f"{self._render_color_badge(category, category_color)} "
                    f"{location}"
                )
                if issue_description:
                    lines.append(f"  描述：{issue_description}")
            lines.append("")

        covered = set()
        for cluster in similary_issues:
            if not isinstance(cluster, dict):
                continue
            matched = cluster.get("matched_issues")
            if not isinstance(matched, list):
                continue
            for item in matched:
                idx = self._safe_int(item)
                if isinstance(idx, int):
                    covered.add(idx)

        remaining = [issue_by_id[k] for k in sorted(issue_by_id.keys()) if k not in covered]
        if remaining:
            lines.extend(["## 其它问题", "", "> 以下问题未被模型归类，已自动补充。", ""])
            for issue in remaining:
                file_path = str(issue.get("filename") or "unknown")
                start_line = self._safe_int(issue.get("start_line"))
                end_line = self._safe_int(issue.get("end_line"))
                severity = str(issue.get("severity_name") or "未知级别")
                category = str(issue.get("category_name") or "未知分类")
                severity_color = str(issue.get("severity_color") or "#7D8599")
                category_color = str(issue.get("category_color") or "#7D8599")
                location = self._format_location(file_path, start_line, end_line)
                issue_description = str(issue.get("description") or "").strip()
                lines.append(
                    "- "
                    f"{self._render_color_badge(severity, severity_color)} "
                    f"{self._render_color_badge(category, category_color)} "
                    f"{location}"
                )
                if issue_description:
                    lines.append(f"  描述：{issue_description}")
            lines.append("")

        if dropped_reasons.get("pr_issue_limit_reached"):
            lines.extend(["> 已达到 PR 问题上限，后续文件未继续评审。", ""])

        return "\n".join(lines).strip()

    def _extract_typical_diff(
        self,
        *,
        file_path: str,
        unified_diff: str | None,
        start_line: int | None,
        end_line: int | None,
    ) -> str:
        normalized = self._normalize_unified_diff_text(file_path=file_path, unified_diff=unified_diff)
        target_line = start_line or end_line or 1
        if PatchSet is None:
            return "\n".join(normalized.splitlines()[:40]).strip()
        try:
            patch_set = PatchSet(StringIO(normalized))
        except Exception:  # noqa: BLE001
            return "\n".join(normalized.splitlines()[:40]).strip()
        if not patch_set:
            return "\n".join(normalized.splitlines()[:40]).strip()
        patch = patch_set[0]
        return self._extract_diff_window(file_path=file_path, patch=patch, target_line=target_line)

    @staticmethod
    def _normalize_unified_diff_text(*, file_path: str, unified_diff: str | None) -> str:
        body = str(unified_diff or "").strip("\n")
        if not body:
            body = "@@ -1,0 +1,0 @@"
        if not body.startswith(("diff --git", "--- ")):
            if "@@" not in body:
                raw_lines = body.splitlines() or [""]
                if not any(line.startswith(("+", "-", " ")) for line in raw_lines):
                    raw_lines = [f"+{line}" for line in raw_lines]
                body = "@@ -1,0 +1,1 @@\n" + "\n".join(raw_lines)
            body = f"--- a/{file_path}\n+++ b/{file_path}\n{body}"
        return body

    @staticmethod
    def _extract_diff_window(*, file_path: str, patch: Any, target_line: int) -> str:
        selected_hunk = patch[0] if len(patch) > 0 else None
        for hunk in patch:
            start = int(getattr(hunk, "target_start", 1))
            length = max(1, int(getattr(hunk, "target_length", 1)))
            if start <= target_line <= (start + length):
                selected_hunk = hunk
                break
        if selected_hunk is None:
            return f"--- a/{file_path}\n+++ b/{file_path}\n@@ -1,0 +1,0 @@"

        hunk_lines = [str(line).rstrip("\n") for line in selected_hunk]
        focus_idx = 0
        for idx, line in enumerate(selected_hunk):
            line_target = getattr(line, "target_line_no", None)
            if line_target == target_line:
                focus_idx = idx
                break
        start_idx = max(0, focus_idx - 8)
        end_idx = min(len(hunk_lines), focus_idx + 9)
        window_lines = hunk_lines[start_idx:end_idx]

        source_start = int(getattr(selected_hunk, "source_start", 1))
        target_start = int(getattr(selected_hunk, "target_start", 1))
        source_length = max(1, int(getattr(selected_hunk, "source_length", 1)))
        target_length = max(1, int(getattr(selected_hunk, "target_length", 1)))
        header = f"@@ -{source_start},{source_length} +{target_start},{target_length} @@"
        return "\n".join([f"--- a/{file_path}", f"+++ b/{file_path}", header, *window_lines]).strip()

    @staticmethod
    def _render_color_badge(label: str, color: str) -> str:
        return (
            f"<span style=\"display:inline-block;padding:0 6px;border-radius:8px;"
            f"background:{color};color:#FFFFFF;line-height:20px;font-size:12px;\">{label}</span>"
        )

    @staticmethod
    def _format_location(file_path: str, start_line: int | None, end_line: int | None) -> str:
        if start_line is None:
            return file_path
        if end_line is None or end_line == start_line:
            return f"{file_path}:{start_line}"
        return f"{file_path}:{start_line}~{end_line}"

    def _invoke_json(
        self,
        *,
        task_id: int,
        node: str,
        extra: dict[str, Any],
        messages: list[Any],
        expected: str,
    ) -> Any:
        text = self._invoke_text(task_id=task_id, node=node, extra=extra, messages=messages)
        cleaned = self._strip_code_fence(text)
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            snippet = cleaned[:500].replace("\n", "\\n")
            logger.error(
                "chain.llm.parse.failed",
                extra={"task_id": task_id, "node": node, "error": str(exc), "response_snippet": snippet, **extra},
            )
            raise

        if expected == "object" and not isinstance(data, dict):
            raise ValueError(f"{node} model response is not a JSON object")
        if expected == "list" and not isinstance(data, list):
            raise ValueError(f"{node} model response is not a JSON list")
        return data

    def _invoke_text(
        self,
        *,
        task_id: int,
        node: str,
        extra: dict[str, Any],
        messages: list[Any],
    ) -> str:
        started = time.perf_counter()
        logger.info("chain.llm.invoke.start", extra={"task_id": task_id, "node": node, **extra})
        response = self.chat_model.invoke(messages)
        content = getattr(response, "content", "")
        if isinstance(content, list):
            content = "".join(str(item) for item in content)
        text = str(content).strip()
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        logger.info(
            "chain.llm.invoke.done",
            extra={"task_id": task_id, "node": node, "elapsed_ms": elapsed_ms, **extra},
        )
        return text

    @staticmethod
    def _strip_code_fence(text: str) -> str:
        cleaned = text.strip()
        if not cleaned.startswith("```"):
            return cleaned
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
        return cleaned.strip()

    @staticmethod
    def _safe_int(value: Any, default: int | None = None) -> int | None:
        try:
            if value is None:
                return default
            return int(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _is_document_file(file_path: str) -> bool:
        return file_path.lower().endswith(".md")

    def _load_taxonomy(self, task_id: int) -> dict[str, Any]:
        if self._taxonomy_cache is not None:
            return self._taxonomy_cache

        logger.info("chain.taxonomy.load.start", extra={"task_id": task_id})
        categories = (
            IssueCategory.query.order_by(IssueCategory.id.asc()).all()
        )
        severities = (
            SeverityLevel.query.order_by(SeverityLevel.id.asc()).all()
        )
        category_payload = [
            {"id": c.id, "name": c.name, "prompt": c.prompt} for c in categories
        ]
        severity_payload = [
            {"id": s.id, "name": s.name, "prompt": s.prompt} for s in severities
        ]
        self._taxonomy_cache = {
            "categories": category_payload,
            "severities": severity_payload,
            "category_map": {c["id"]: c["name"] for c in category_payload},
            "severity_map": {s["id"]: s["name"] for s in severity_payload},
            "category_color_map": {c.id: c.color for c in categories},
            "severity_color_map": {s.id: s.color for s in severities},
        }
        logger.info(
            "chain.taxonomy.load.done",
            extra={
                "task_id": task_id,
                "category_count": len(category_payload),
                "severity_count": len(severity_payload),
            },
        )
        return self._taxonomy_cache

    def _load_project_file_exclude_patterns(self, *, pr_id: int) -> list[re.Pattern[str]]:
        pr = PullRequest.query.get(pr_id)
        if not pr or pr.project_id is None:
            return []
        project = Project.query.get(pr.project_id)
        if not project:
            return []
        rows = [item.strip() for item in (project.file_exclude_patterns or "").splitlines() if item.strip()]
        patterns: list[re.Pattern[str]] = []
        for row in rows:
            try:
                patterns.append(re.compile(row))
            except re.error:
                logger.warning(
                    "project file exclude pattern ignored due to invalid regex",
                    extra={"pr_id": pr_id, "pattern": row},
                )
        return patterns

    @staticmethod
    def _attach_runtime_line(*, summary_markdown: str, elapsed_ms: int) -> str:
        text = (summary_markdown or "").strip()
        if not text:
            return text
        elapsed_seconds = elapsed_ms / 1000
        runtime_line = f"运行时间：{elapsed_seconds:.2f}s ({elapsed_ms}ms)"
        lines = text.splitlines()
        if len(lines) >= 2 and lines[0].startswith("## "):
            return "\n".join([lines[0], "", runtime_line, *lines[1:]]).strip()
        return f"{runtime_line}\n\n{text}".strip()
