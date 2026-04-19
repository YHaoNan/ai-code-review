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
        repo_path = None

        try:
            for step in self.steps:
                output = step.run(output)
                repo_path = output.get("repo_path")
        finally:
            if repo_path:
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
