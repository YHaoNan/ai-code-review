from __future__ import annotations

import ast
from typing import Any

from .base import AstParser


class PythonAstParser(AstParser):
    def support_suffix(self) -> set[str]:
        return {".py"}

    def build_ast(self, file_content: str) -> Any:
        tree = ast.parse(file_content)
        return ast.dump(tree, indent=2)
