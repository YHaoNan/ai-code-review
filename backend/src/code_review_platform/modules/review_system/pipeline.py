from __future__ import annotations

from pathlib import Path
import time
from typing import Any

from .contracts import SourceConnector
from .llm_factory import ReviewModelFactory
from .pipeline_steps import (
    AstParseStep,
    CloneRepositoryStep,
    FetchDiffStep,
    InitializeConfigStep,
    IssueReviewStep,
    PipelineContext,
    RelationContextStep,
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
            InitializeConfigStep(),     # 初始化配置、环境、上下文全局变量/函数
            CloneRepositoryStep(),      # 克隆仓库
            AstParseStep(),             # 构建AST
            FetchDiffStep(connector),   # 获取Diff（文件级 unified diff）
            RelationContextStep(),      # 转换 文件级 unified diff -> 具体的带行号的修改片段 + 对应ast路径 TODO rename to SnippetExtractStep
            # Add ContextFillStep       # 逐个文件利用 ast 填充更多上下文
            IssueReviewStep(settings=settings, chat_model=chat_model, prompt_loader=prompt_loader),
            SummaryStep(chat_model=chat_model, prompt_loader=prompt_loader),
        ]

    def run(
        self, *, pr_id: int, task_id: int
    ) -> tuple[str, list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
        started = time.perf_counter()
        output: PipelineContext = {"pr_id": pr_id, "task_id": task_id}
        repo_path = None

        try:
            for step in self.steps:
                step.run(output)
                repo_path = output.get("repo_path")
        finally:
            if repo_path and hasattr(CloneRepositoryStep, "cleanup_repo"):
                CloneRepositoryStep.cleanup_repo(repo_path)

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
