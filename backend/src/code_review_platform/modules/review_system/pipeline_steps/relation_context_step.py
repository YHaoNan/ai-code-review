from __future__ import annotations

from .base import PipelineContext, ReviewPipelineStep


class RelationContextStep(ReviewPipelineStep):
    name = "relation_context"

    def run(self, context: PipelineContext) -> PipelineContext:
        return context
