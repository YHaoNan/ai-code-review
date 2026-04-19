from __future__ import annotations

from .base import PipelineContext, ReviewPipelineStep


class CloneRepositoryStep(ReviewPipelineStep):
    name = "clone_repository"

    def run(self, context: PipelineContext) -> PipelineContext:
        return context
