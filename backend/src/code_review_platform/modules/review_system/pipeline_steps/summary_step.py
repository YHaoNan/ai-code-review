from __future__ import annotations

import json
import logging
import time
from collections import Counter
from io import StringIO
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from ...utils.badge import build_review_badges
from ..prompt_loader import PromptTemplateLoader
from .base import PipelineContext, ReviewPipelineStep

try:
    from unidiff import PatchSet
except Exception:  # noqa: BLE001
    PatchSet = None

logger = logging.getLogger(__name__)


class SummaryStep(ReviewPipelineStep):
    name = "summary"

    def __init__(self, *, chat_model: Any, prompt_loader: PromptTemplateLoader) -> None:
        self.chat_model = chat_model
        self.prompt_loader = prompt_loader

    def run(self, context: PipelineContext) -> PipelineContext:
        pr_id = int(context["pr_id"])
        task_id = int(context["task_id"])
        issues = list(context["issues"])
        dropped_reasons = dict(context["dropped_reasons_json"])
        files = list(context.get("files") or [])
        category_map = dict(context.get("category_map") or {})
        severity_map = dict(context.get("severity_map") or {})
        category_color_map = dict(context.get("category_color_map") or {})
        severity_color_map = dict(context.get("severity_color_map") or {})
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
        context["summary_markdown"] = summary_markdown
        return context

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
            ("；".join(f"{name}类问题：{count}个" for name, count in category_counts.items()) if category_counts else "问题类型：无"),
            "",
            ("；".join(f"{name}问题：{count}个" for name, count in severity_counts.items()) if severity_counts else "严重性：无"),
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
    def attach_runtime_line(*, summary_markdown: str, elapsed_ms: int) -> str:
        text = (summary_markdown or "").strip()
        if not text:
            return text
        elapsed_seconds = elapsed_ms / 1000
        runtime_line = f"运行时间：{elapsed_seconds:.2f}s ({elapsed_ms}ms)"
        lines = text.splitlines()
        if len(lines) >= 2 and lines[0].startswith("## "):
            return "\n".join([lines[0], "", runtime_line, *lines[1:]]).strip()
        return f"{runtime_line}\n\n{text}".strip()
