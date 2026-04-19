from __future__ import annotations

import tree_sitter_java
from tree_sitter import Language, Parser


def _parser_for_java() -> Parser:
    language = Language(tree_sitter_java.language())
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


def test_tree_sitter_parses_java_source():
    source = b"""
public class Example {
    private final int threshold = 3;

    public String greet(String name) {
        if (name == null) {
            return "guest";
        }
        return "hello, " + name;
    }
}
"""

    tree = _parser_for_java().parse(source)
    root = tree.root_node

    assert root.type == "program"
    assert not root.has_error
    assert _has_node_type(root, "class_declaration")
    assert _has_node_type(root, "method_declaration")
    assert _has_node_type(root, "if_statement")
