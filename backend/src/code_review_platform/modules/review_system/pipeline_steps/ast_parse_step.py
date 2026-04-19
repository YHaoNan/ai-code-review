from __future__ import annotations

from .base import PipelineContext, ReviewPipelineStep


class AstParseStep(ReviewPipelineStep):
    name = "ast_parse"

    def run(self, context: PipelineContext) -> PipelineContext:
        return context
