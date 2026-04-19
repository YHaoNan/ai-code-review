from __future__ import annotations

from typing import Any


PipelineContext = dict[str, Any]


class ReviewPipelineStep:
    name: str

    def run(self, context: PipelineContext) -> PipelineContext:
        raise NotImplementedError
