from __future__ import annotations

import pytest

from code_review_platform.modules.ast_parser import (
    FunctionScope,
    ImportScope,
    PythonParseError,
    PythonParserService,
    SymbolRefKind,
    VariableScope,
)


def _symbol_ref_tuples(source: str) -> set[tuple[str | None, SymbolRefKind, str, str | None]]:
    result = PythonParserService.parse_source(source)
    return {(item.owner_function, item.kind, item.name, item.full_name) for item in result.symbol_refs}


def test_parser_returns_structured_result_and_timing():
    result = PythonParserService.parse_source(
        """
import requests

VALUE = 1

def helper():
    return VALUE
"""
    )

    assert [item.name for item in result.imports] == ["requests"]
    assert [item.name for item in result.functions] == ["helper"]
    assert [item.name for item in result.variables] == ["VALUE"]
    assert result.functions[0].range.start == 6
    assert result.timing.elapsed_ms >= 0


def test_parser_reports_invalid_python_with_timing():
    with pytest.raises(PythonParseError) as exc_info:
        PythonParserService.parse_source("def broken(:\n    pass\n")

    assert exc_info.value.elapsed_ms >= 0


def test_import_extraction_handles_aliases_relative_internal_and_external_scopes():
    result = PythonParserService.parse_source(
        """
import requests
import urllib.parse as urlparse
from pathlib import Path as FilePath
from .models import Project, Tag as Label
from code_review_platform.modules.review_system import pipeline
"""
    )

    imports = {item.name: item for item in result.imports}

    assert imports["requests"].source_module == "requests"
    assert imports["requests"].scope == ImportScope.EXTERNAL
    assert imports["urlparse"].source_module == "urllib.parse"
    assert imports["FilePath"].source_module == "pathlib"
    assert imports["Project"].scope == ImportScope.INTERNAL
    assert imports["Label"].scope == ImportScope.INTERNAL
    assert imports["pipeline"].scope == ImportScope.INTERNAL


def test_top_level_functions_exclude_nested_functions_and_class_methods():
    result = PythonParserService.parse_source(
        """
class Worker:
    def method(self):
        pass

def outer():
    def inner():
        pass
    return inner

def sibling():
    pass
"""
    )

    functions = {(item.name, item.scope, item.parent_function, item.owner_class) for item in result.functions}

    assert ("method", FunctionScope.CLASS, None, "Worker") in functions
    assert ("outer", FunctionScope.GLOBAL, None, None) in functions
    assert ("inner", FunctionScope.ENCLOSING_FUNCTION, "outer", None) in functions
    assert ("sibling", FunctionScope.GLOBAL, None, None) in functions


def test_variables_include_globals_destructuring_and_locals():
    result = PythonParserService.parse_source(
        """
DEFAULT_TIMEOUT = 30
HOST, PORT = load_config()

def configure():
    local_value = 1
    return HOST
"""
    )

    assert ("DEFAULT_TIMEOUT", VariableScope.GLOBAL, None) in {
        (item.name, item.scope, item.owner_function) for item in result.variables
    }
    assert ("HOST", VariableScope.GLOBAL, None) in {
        (item.name, item.scope, item.owner_function) for item in result.variables
    }
    assert ("PORT", VariableScope.GLOBAL, None) in {
        (item.name, item.scope, item.owner_function) for item in result.variables
    }
    assert ("local_value", VariableScope.LOCAL, "configure") in {
        (item.name, item.scope, item.owner_function) for item in result.variables
    }


def test_variable_range_covers_full_multiline_assignment():
    result = PythonParserService.parse_source(
        """
def create_rule(name, summary, content, exclude_patterns):
    item = Rule(
        name=name,
        summary=summary,
        content=content,
        exclude_file_patterns=exclude_patterns,
    )
    return item
"""
    )

    item = next(variable for variable in result.variables if variable.name == "item")

    assert item.range.start == 3
    assert item.range.end == 8


def test_instance_variable_records_object_and_object_symbol_id():
    result = PythonParserService.parse_source(
        """
def update(prompt):
    item = SeverityLevel()
    item.prompt = prompt
    return item
"""
    )

    item = next(variable for variable in result.variables if variable.name == "item")
    prompt_attr = next(variable for variable in result.variables if variable.full_name == "item.prompt")

    assert item.id
    assert prompt_attr.id
    assert prompt_attr.name == "prompt"
    assert prompt_attr.object_name == "item"
    assert prompt_attr.full_name == "item.prompt"
    assert prompt_attr.object_symbol_id == item.id


def test_symbol_refs_include_import_function_global_and_unknown_names():
    refs = _symbol_ref_tuples(
        """
import requests as http

DEFAULT_TIMEOUT = 30

def helper():
    return DEFAULT_TIMEOUT

def analyze(content):
    local_value = content.strip()
    http.get(content)
    helper()
    missing_symbol(local_value)
    return DEFAULT_TIMEOUT
"""
    )

    assert ("analyze", SymbolRefKind.METHOD_CALL, "http", "http.get") in refs
    assert ("analyze", SymbolRefKind.CALL, "helper", None) in refs
    assert ("analyze", SymbolRefKind.READ, "DEFAULT_TIMEOUT", None) in refs
    assert ("analyze", SymbolRefKind.CALL, "missing_symbol", None) in refs


def test_variable_reads_are_not_classified_as_function_calls():
    refs = _symbol_ref_tuples(
        """
VALUE = 10

def helper():
    return VALUE

def analyze():
    current = VALUE
    helper()
    return current
"""
    )

    assert ("analyze", SymbolRefKind.READ, "VALUE", None) in refs
    assert ("analyze", SymbolRefKind.CALL, "helper", None) in refs
    assert ("analyze", SymbolRefKind.CALL, "VALUE", None) not in refs


def test_assignment_target_is_not_recorded_as_read_ref():
    result = PythonParserService.parse_source(
        """
def analyze(source):
    current = source.value
    return current
"""
    )

    assert not any(
        ref.owner_function == "analyze"
        and ref.kind == SymbolRefKind.READ
        and ref.name == "current"
        and ref.range.start == 3
        for ref in result.symbol_refs
    )
    assert ("analyze", SymbolRefKind.ATTRIBUTE_READ, "source", "source.value") in {
        (ref.owner_function, ref.kind, ref.name, ref.full_name) for ref in result.symbol_refs
    }


def test_parser_collects_classes_decorators_method_calls_and_instance_attrs():
    result = PythonParserService.parse_source(
        """
class Worker(Base):
    state = "ready"

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str):
        self._name = value

    def run(self, target):
        target.invoke()
"""
    )

    assert result.classes[0].name == "Worker"
    assert result.classes[0].id
    assert result.classes[0].parents == ["Base"]
    assert ("state", VariableScope.CLASS, "Worker") in {
        (item.name, item.scope, item.owner_class) for item in result.variables
    }
    assert ("_name", VariableScope.INSTANCE, "name", "Worker") in {
        (item.name, item.scope, item.owner_function, item.owner_class) for item in result.variables
    }
    assert ("property", SymbolRefKind.DECORATOR, "name") in {
        (item.full_name or item.name, item.kind, item.owner_function) for item in result.symbol_refs
    }
    assert ("name.setter", SymbolRefKind.DECORATOR, "name") in {
        (item.full_name or item.name, item.kind, item.owner_function) for item in result.symbol_refs
    }
    assert ("target.invoke", SymbolRefKind.METHOD_CALL, "target", "invoke") in {
        (item.full_name, item.kind, item.object_name, item.member_name) for item in result.symbol_refs
    }


def test_overload_signatures_are_merged_into_implementation_function():
    result = PythonParserService.parse_source(
        """
from typing import overload

@overload
def parse(value: str) -> str: ...

@overload
def parse(value: int) -> int: ...

def parse(value):
    return value
"""
    )

    parse_functions = [item for item in result.functions if item.name == "parse"]

    assert len(parse_functions) == 1
    assert parse_functions[0].id
    assert len(parse_functions[0].ranges) == 3


def test_parser_real_file():
    with open("D:\\WorkSpace\\src\\llm\\ai-code-review\\backend\\src\\code_review_platform\\modules\\config_management\\service.py", encoding="utf-8") as f:
        result = PythonParserService.parse_source(f.read())
        print(result)
