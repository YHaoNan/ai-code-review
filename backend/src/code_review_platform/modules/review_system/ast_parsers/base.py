from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class AstParser(ABC):
    @abstractmethod
    def support_suffix(self) -> set[str]:
        """Return supported file suffixes, e.g. {'.py'}."""

    @abstractmethod
    def build_ast(self, file_content: str) -> Any:
        """Build and return AST payload for the given file content."""
