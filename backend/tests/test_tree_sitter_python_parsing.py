from __future__ import annotations

import tree_sitter_python
from tree_sitter import Language, Parser


def _parser_for_python() -> Parser:
    language = Language(tree_sitter_python.language())
    try:
        return Parser(language)
    except TypeError:
        parser = Parser()
        if hasattr(parser, "set_language"):
            parser.set_language(language)
        else:
            parser.language = language
        return parser


def _has_node_type(node, expected_type: str) -> bool:
    if node.type == expected_type:
        return True
    return any(_has_node_type(child, expected_type) for child in node.children)


def test_tree_sitter_parses_python_source():
    source = b"""
class Greeter:
    def greet(self, name: str) -> str:
        if not name:
            return "guest"
        return f"hello, {name}"
"""

    tree = _parser_for_python().parse(source)
    root = tree.root_node

    assert root.type == "module"
    assert not root.has_error
    assert _has_node_type(root, "class_definition")
    assert _has_node_type(root, "function_definition")
    assert _has_node_type(root, "if_statement")
