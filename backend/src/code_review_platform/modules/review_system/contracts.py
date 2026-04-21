from __future__ import annotations

from typing import Any, Protocol

from .errors import BadRequestError


class SourceConnector(Protocol):
    def get_pull_request_diff(self, pr_id: int) -> list[dict[str, Any]]:
        ...

    def get_branch_files(self, pr_id: int, branch_role: str, filenames: list[str]) -> dict[str, Any]:
        ...

    def report_review_result(
        self,
        pr_id: int,
        task_id: int,
        summary_markdown: str,
        issues: list[dict[str, Any]],
    ) -> dict[str, Any]:
        ...

    def build_clone_url(self, pr_id: int) -> str:
        """Build authenticated HTTPS clone URL for the repository."""
        ...


class ConnectorRegistry:
    _factories: dict[str, Any] = {}

    @classmethod
    def register(cls, source_type: str, factory: Any) -> None:
        cls._factories[source_type.lower()] = factory

    @classmethod
    def get_connector(cls, source_type: str) -> SourceConnector:
        factory = cls._factories.get((source_type or "").lower())
        if not factory:
            raise BadRequestError(f"unsupported source_type: {source_type}")
        return factory()

