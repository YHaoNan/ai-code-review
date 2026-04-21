from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
import time
from typing import Iterable

import tree_sitter_python
from tree_sitter import Language, Node, Parser


PROJECT_PACKAGE_PREFIXES = ("code_review_platform",)


class ImportScope(StrEnum):
    INTERNAL = "internal"
    EXTERNAL = "external"


class ImportKind(StrEnum):
    IMPORT_MODULE = "IMPORT_MODULE"
    FROM_IMPORT = "FROM_IMPORT"
    WILDCARD = "WILDCARD"


class VariableScope(StrEnum):
    GLOBAL = "GLOBAL"
    CLASS = "CLASS"
    LOCAL = "LOCAL"
    INSTANCE = "INSTANCE"


class FunctionScope(StrEnum):
    GLOBAL = "GLOBAL"
    CLASS = "CLASS"
    ENCLOSING_FUNCTION = "ENCLOSING_FUNCTION"


class SymbolRefKind(StrEnum):
    READ = "READ"
    WRITE = "WRITE"
    CALL = "CALL"
    METHOD_CALL = "METHOD_CALL"
    ATTRIBUTE_READ = "ATTRIBUTE_READ"
    ATTRIBUTE_WRITE = "ATTRIBUTE_WRITE"
    TYPE_ANNOTATION = "TYPE_ANNOTATION"
    DECORATOR = "DECORATOR"
    INHERIT = "INHERIT"


@dataclass(frozen=True)
class Range:
    start: int
    end: int


@dataclass(frozen=True)
class ImportSymbol:
    name: str
    source_module: str
    scope: ImportScope
    range: Range | None = None
    kind: ImportKind = ImportKind.IMPORT_MODULE
    owner_function: str | None = None
    id: str = ""


@dataclass(frozen=True)
class VariableSymbol:
    name: str
    scope: VariableScope
    range: Range
    owner_function: str | None = None
    owner_class: str | None = None
    object_name: str | None = None
    full_name: str | None = None
    object_symbol_id: str | None = None
    id: str = ""


@dataclass(frozen=True)
class FileFunction:
    name: str
    range: Range
    scope: FunctionScope = FunctionScope.GLOBAL
    decorators: list[str] = field(default_factory=list)
    parent_function: str | None = None
    owner_class: str | None = None
    ranges: list[Range] = field(default_factory=list)
    id: str = ""


@dataclass(frozen=True)
class ClassSymbol:
    name: str
    range: Range
    parents: list[str] = field(default_factory=list)
    decorators: list[str] = field(default_factory=list)
    id: str = ""


@dataclass(frozen=True)
class SymbolRef:
    name: str
    kind: SymbolRefKind
    range: Range
    owner_function: str | None = None
    owner_class: str | None = None
    object_name: str | None = None
    member_name: str | None = None
    full_name: str | None = None
    id: str = ""


@dataclass(frozen=True)
class TimingMetadata:
    elapsed_ms: float


@dataclass(frozen=True)
class PythonParseResult:
    imports: list[ImportSymbol]
    variables: list[VariableSymbol]
    functions: list[FileFunction]
    classes: list[ClassSymbol] = field(default_factory=list)
    symbol_refs: list[SymbolRef] = field(default_factory=list)
    timing: TimingMetadata = field(default_factory=lambda: TimingMetadata(elapsed_ms=0.0))


class PythonParseError(Exception):
    def __init__(self, message: str, elapsed_ms: float) -> None:
        super().__init__(message)
        self.elapsed_ms = elapsed_ms


@dataclass
class _Context:
    function: str | None = None
    class_name: str | None = None
    function_scope: FunctionScope = FunctionScope.GLOBAL


@dataclass
class _Collected:
    imports: list[ImportSymbol] = field(default_factory=list)
    variables: list[VariableSymbol] = field(default_factory=list)
    functions: list[FileFunction] = field(default_factory=list)
    classes: list[ClassSymbol] = field(default_factory=list)
    symbol_refs: list[SymbolRef] = field(default_factory=list)


def _python_parser() -> Parser:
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


def _node_text(source: bytes, node: Node) -> str:
    return source[node.start_byte:node.end_byte].decode("utf-8")


def _range(node: Node) -> Range:
    return Range(start=node.start_point[0] + 1, end=node.end_point[0] + 1)


def _symbol_id(
    kind: str,
    name: str,
    range_: Range | None,
    owner_function: str | None = None,
    owner_class: str | None = None,
    extra: str | None = None,
) -> str:
    parts = [
        kind,
        owner_class or "",
        owner_function or "",
        name,
        str(range_.start if range_ else ""),
        str(range_.end if range_ else ""),
    ]
    if extra:
        parts.append(extra)
    return ":".join(parts)


def _named_children(node: Node | None) -> list[Node]:
    if node is None:
        return []
    return list(node.named_children)


def _walk(node: Node) -> Iterable[Node]:
    yield node
    for child in _named_children(node):
        yield from _walk(child)


def _first_named_child(node: Node, node_type: str) -> Node | None:
    for child in _named_children(node):
        if child.type == node_type:
            return child
    return None


def _function_name(source: bytes, node: Node) -> str:
    name_node = _first_named_child(node, "identifier")
    return _node_text(source, name_node) if name_node is not None else ""


def _dotted_name(source: bytes, node: Node) -> str:
    if node.type in {"dotted_name", "identifier", "attribute"}:
        return _node_text(source, node).lstrip("@")
    dotted = _first_named_child(node, "dotted_name")
    if dotted is not None:
        return _node_text(source, dotted)
    identifier = _first_named_child(node, "identifier")
    if identifier is not None:
        return _node_text(source, identifier)
    return _node_text(source, node).lstrip("@")


def _decorator_name(source: bytes, node: Node) -> str:
    text = _node_text(source, node).strip()
    if text.startswith("@"):
        text = text[1:].strip()
    if "(" in text:
        text = text.split("(", 1)[0].strip()
    return text


def _decorators(source: bytes, decorated_node: Node | None) -> list[str]:
    if decorated_node is None or decorated_node.type != "decorated_definition":
        return []
    return [_decorator_name(source, child) for child in _named_children(decorated_node) if child.type == "decorator"]


def _decorated_target(node: Node) -> Node:
    if node.type != "decorated_definition":
        return node
    for child in reversed(_named_children(node)):
        if child.type in {"function_definition", "class_definition"}:
            return child
    return node


def _import_binding_name(module: str, alias: str | None) -> str:
    if alias:
        return alias
    return module.split(".", 1)[0]


def _aliased_import_parts(source: bytes, node: Node) -> tuple[str, str | None]:
    children = _named_children(node)
    module_node = next((child for child in children if child.type in {"dotted_name", "identifier"}), None)
    alias_node = children[-1] if children and children[-1].type == "identifier" else None
    module = _dotted_name(source, module_node or node)
    alias = _node_text(source, alias_node) if alias_node is not None and alias_node is not module_node else None
    return module, alias


def _is_internal_import(module: str, is_relative: bool) -> bool:
    return is_relative or module.startswith(PROJECT_PACKAGE_PREFIXES)


def _extract_assignment_targets(source: bytes, node: Node) -> list[str]:
    if node.type == "identifier":
        return [_node_text(source, node)]
    if node.type == "attribute":
        return [_node_text(source, node)]
    if node.type in {"pattern_list", "tuple_pattern", "list_pattern"}:
        targets: list[str] = []
        for child in _named_children(node):
            targets.extend(_extract_assignment_targets(source, child))
        return targets
    return []


def _assignment_target_node(node: Node) -> Node | None:
    if node.type in {"assignment", "augmented_assignment"}:
        children = _named_children(node)
        return children[0] if children else None
    if node.type == "expression_statement":
        assignment = _first_named_child(node, "assignment") or _first_named_child(node, "augmented_assignment")
        if assignment is not None:
            return _assignment_target_node(assignment)
    return None


def _assignment_value_node(node: Node) -> Node | None:
    if node.type in {"assignment", "augmented_assignment"}:
        children = _named_children(node)
        return children[-1] if len(children) >= 2 else None
    if node.type == "expression_statement":
        assignment = _first_named_child(node, "assignment") or _first_named_child(node, "augmented_assignment")
        if assignment is not None:
            return _assignment_value_node(assignment)
    return None


def _parameters(source: bytes, function_node: Node) -> list[tuple[str, Node]]:
    params = _first_named_child(function_node, "parameters")
    result: list[tuple[str, Node]] = []
    for child in _named_children(params):
        if child.type == "identifier":
            result.append((_node_text(source, child), child))
        elif child.type == "typed_parameter":
            identifier = _first_named_child(child, "identifier")
            if identifier is not None:
                result.append((_node_text(source, identifier), identifier))
    return result


def _attribute_parts(source: bytes, node: Node) -> tuple[str, str, str] | None:
    if node.type != "attribute":
        return None
    identifiers = [child for child in _named_children(node) if child.type == "identifier"]
    if len(identifiers) < 2:
        return None
    object_name = _node_text(source, identifiers[0])
    member_name = _node_text(source, identifiers[-1])
    return object_name, member_name, _node_text(source, node)


def _call_ref(source: bytes, node: Node, context: _Context) -> SymbolRef | None:
    function_node = _named_children(node)[0] if _named_children(node) else None
    if function_node is None:
        return None
    if function_node.type == "identifier":
        return SymbolRef(
            name=_node_text(source, function_node),
            kind=SymbolRefKind.CALL,
            range=_range(node),
            owner_function=context.function,
            owner_class=context.class_name,
        )
    parts = _attribute_parts(source, function_node)
    if parts is None:
        return None
    object_name, member_name, full_name = parts
    return SymbolRef(
        name=object_name,
        kind=SymbolRefKind.METHOD_CALL,
        range=_range(node),
        owner_function=context.function,
        owner_class=context.class_name,
        object_name=object_name,
        member_name=member_name,
        full_name=full_name,
    )


def _extract_identifier_refs(source: bytes, node: Node, context: _Context, kind: SymbolRefKind) -> list[SymbolRef]:
    refs: list[SymbolRef] = []
    for child in _walk(node):
        if child.type == "identifier":
            refs.append(
                SymbolRef(
                    name=_node_text(source, child),
                    kind=kind,
                    range=_range(child),
                    owner_function=context.function,
                    owner_class=context.class_name,
                )
            )
    return refs


def _function_signature_refs(source: bytes, node: Node, context: _Context) -> list[SymbolRef]:
    refs: list[SymbolRef] = []
    for child in _named_children(node):
        if child.type == "block":
            continue
        if child.type == "type":
            refs.extend(_extract_identifier_refs(source, child, context, SymbolRefKind.TYPE_ANNOTATION))
        elif child.type == "parameters":
            for param_child in _named_children(child):
                if param_child.type == "typed_parameter":
                    refs.extend(_extract_identifier_refs(source, param_child, context, SymbolRefKind.TYPE_ANNOTATION))
    return refs


def _collect_refs(source: bytes, node: Node, context: _Context) -> list[SymbolRef]:
    refs: list[SymbolRef] = []
    for child in _walk(node):
        if child.type == "call":
            ref = _call_ref(source, child, context)
            if ref is not None:
                refs.append(ref)
            continue
        if child.type == "attribute":
            parts = _attribute_parts(source, child)
            if parts is None:
                continue
            object_name, member_name, full_name = parts
            target_parent = getattr(child, "parent", None)
            parent_target = _assignment_target_node(target_parent) if target_parent is not None else None
            kind = SymbolRefKind.ATTRIBUTE_WRITE if parent_target is child else SymbolRefKind.ATTRIBUTE_READ
            refs.append(
                SymbolRef(
                    name=object_name,
                    kind=kind,
                    range=_range(child),
                    owner_function=context.function,
                    owner_class=context.class_name,
                    object_name=object_name,
                    member_name=member_name,
                    full_name=full_name,
                )
            )
        elif child.type == "type":
            refs.extend(_extract_identifier_refs(source, child, context, SymbolRefKind.TYPE_ANNOTATION))
        elif child.type == "identifier":
            parent = getattr(child, "parent", None)
            if parent is not None and parent.type in {"function_definition", "class_definition", "parameters", "typed_parameter", "attribute"}:
                continue
            refs.append(
                SymbolRef(
                    name=_node_text(source, child),
                    kind=SymbolRefKind.READ,
                    range=_range(child),
                    owner_function=context.function,
                    owner_class=context.class_name,
                )
            )
    return _dedupe_symbol_refs(refs)


def _dedupe_imports(imports: list[ImportSymbol]) -> list[ImportSymbol]:
    seen: set[tuple[str, str, str, str | None]] = set()
    result: list[ImportSymbol] = []
    for item in imports:
        key = (item.name, item.source_module, item.kind, item.owner_function)
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def _dedupe_symbol_refs(refs: list[SymbolRef]) -> list[SymbolRef]:
    seen: set[tuple[str, SymbolRefKind, int, int, str | None, str | None]] = set()
    result: list[SymbolRef] = []
    for item in refs:
        key = (item.name, item.kind, item.range.start, item.range.end, item.owner_function, item.full_name)
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def _assign_ids(collected: _Collected) -> None:
    for item in collected.imports:
        object.__setattr__(
            item,
            "id",
            _symbol_id("import", item.name, item.range, item.owner_function, extra=item.source_module),
        )
    for item in collected.variables:
        object.__setattr__(
            item,
            "id",
            _symbol_id("variable", item.full_name or item.name, item.range, item.owner_function, item.owner_class),
        )
    for item in collected.functions:
        object.__setattr__(
            item,
            "id",
            _symbol_id("function", item.name, item.range, item.parent_function, item.owner_class),
        )
    for item in collected.classes:
        object.__setattr__(item, "id", _symbol_id("class", item.name, item.range))
    for item in collected.symbol_refs:
        object.__setattr__(
            item,
            "id",
            _symbol_id("ref", item.full_name or item.name, item.range, item.owner_function, item.owner_class, item.kind),
        )
    _assign_object_symbol_ids(collected.variables)


def _assign_object_symbol_ids(variables: list[VariableSymbol]) -> None:
    result: list[VariableSymbol] = []
    for item in variables:
        if item.scope != VariableScope.INSTANCE or not item.object_name:
            result.append(item)
            continue

        object_symbol = _latest_visible_variable(result, item)
        if object_symbol is not None:
            object.__setattr__(item, "object_symbol_id", object_symbol.id)
        result.append(item)


def _latest_visible_variable(variables: list[VariableSymbol], item: VariableSymbol) -> VariableSymbol | None:
    candidates = [
        variable
        for variable in variables
        if variable.name == item.object_name
        and variable.owner_function == item.owner_function
        and variable.owner_class == item.owner_class
        and variable.range.start <= item.range.start
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda variable: (variable.range.start, variable.range.end))


class PythonParserService:
    @staticmethod
    def parse_source(source: str) -> PythonParseResult:
        started_at = time.perf_counter()
        source_bytes = source.encode("utf-8")
        tree = _python_parser().parse(source_bytes)
        root = tree.root_node

        if root.has_error:
            elapsed_ms = (time.perf_counter() - started_at) * 1000
            raise PythonParseError("Python source contains syntax errors", elapsed_ms)

        collected = _Collected()
        PythonParserService._collect_children(source_bytes, root, _Context(), collected)
        _assign_ids(collected)
        imports = _dedupe_imports(collected.imports)
        functions = PythonParserService._merge_overloads(collected.functions)
        elapsed_ms = (time.perf_counter() - started_at) * 1000

        return PythonParseResult(
            imports=imports,
            variables=collected.variables,
            functions=functions,
            classes=collected.classes,
            symbol_refs=_dedupe_symbol_refs(collected.symbol_refs),
            timing=TimingMetadata(elapsed_ms=elapsed_ms),
        )

    @staticmethod
    def _collect_children(source: bytes, node: Node, context: _Context, collected: _Collected) -> None:
        for child in _named_children(node):
            target = _decorated_target(child)
            decorators = _decorators(source, child)
            if target.type in {"import_statement", "import_from_statement"}:
                collected.imports.extend(PythonParserService._collect_imports(source, target, context.function))
            elif target.type == "class_definition":
                PythonParserService._collect_class(source, target, decorators, context, collected)
            elif target.type == "function_definition":
                PythonParserService._collect_function(source, target, decorators, child, context, collected)
            else:
                is_assignment = PythonParserService._collect_assignment(source, child, context, collected)
                ref_node = _assignment_value_node(child) if is_assignment else child
                if ref_node is not None:
                    collected.symbol_refs.extend(_collect_refs(source, ref_node, context))

    @staticmethod
    def _collect_imports(source: bytes, node: Node, owner_function: str | None = None) -> list[ImportSymbol]:
        imports: list[ImportSymbol] = []
        if node.type == "import_statement":
            for child in _named_children(node):
                if child.type == "aliased_import":
                    module, alias = _aliased_import_parts(source, child)
                elif child.type == "dotted_name":
                    module, alias = _node_text(source, child), None
                else:
                    continue
                imports.append(
                    ImportSymbol(
                        name=_import_binding_name(module, alias),
                        source_module=module,
                        scope=ImportScope.EXTERNAL,
                        range=_range(node),
                        kind=ImportKind.IMPORT_MODULE,
                        owner_function=owner_function,
                    )
                )
        elif node.type == "import_from_statement":
            children = _named_children(node)
            source_node = children[0] if children else None
            is_relative = source_node is not None and source_node.type == "relative_import"
            source_module = _node_text(source, source_node).lstrip(".") if source_node is not None else ""
            scope = ImportScope.INTERNAL if _is_internal_import(source_module, is_relative) else ImportScope.EXTERNAL
            for child in children[1:]:
                if child.type == "wildcard_import":
                    imports.append(ImportSymbol("*", source_module, scope, _range(node), ImportKind.WILDCARD, owner_function))
                elif child.type == "aliased_import":
                    imported_name, alias = _aliased_import_parts(source, child)
                    binding = alias or imported_name.split(".", 1)[0]
                    imports.append(ImportSymbol(binding, source_module, scope, _range(node), ImportKind.FROM_IMPORT, owner_function))
                elif child.type in {"dotted_name", "identifier"}:
                    imported_name = _node_text(source, child)
                    binding = imported_name.split(".", 1)[0]
                    imports.append(ImportSymbol(binding, source_module, scope, _range(node), ImportKind.FROM_IMPORT, owner_function))
        return imports

    @staticmethod
    def _collect_class(
        source: bytes,
        node: Node,
        decorators: list[str],
        context: _Context,
        collected: _Collected,
    ) -> None:
        name_node = _first_named_child(node, "identifier")
        if name_node is None:
            return
        name = _node_text(source, name_node)
        argument_list = _first_named_child(node, "argument_list")
        parents = [_node_text(source, child) for child in _named_children(argument_list) if child.type in {"identifier", "attribute"}]
        collected.classes.append(ClassSymbol(name=name, range=_range(node), parents=parents, decorators=decorators))
        class_context = _Context(function=None, class_name=name, function_scope=FunctionScope.CLASS)
        for decorator in decorators:
            collected.symbol_refs.append(SymbolRef(decorator, SymbolRefKind.DECORATOR, _range(node), owner_class=name, full_name=decorator))
        for parent in parents:
            collected.symbol_refs.append(SymbolRef(parent, SymbolRefKind.INHERIT, _range(argument_list or node), owner_class=name))
        block = _first_named_child(node, "block")
        PythonParserService._collect_children(source, block or node, class_context, collected)

    @staticmethod
    def _collect_function(
        source: bytes,
        node: Node,
        decorators: list[str],
        range_node: Node,
        context: _Context,
        collected: _Collected,
    ) -> None:
        name = _function_name(source, node)
        if not name:
            return
        scope = FunctionScope.CLASS if context.class_name and context.function is None else (
            FunctionScope.ENCLOSING_FUNCTION if context.function else FunctionScope.GLOBAL
        )
        function_range = _range(range_node)
        collected.functions.append(
            FileFunction(
                name=name,
                range=function_range,
                scope=scope,
                decorators=decorators,
                parent_function=context.function,
                owner_class=context.class_name if scope == FunctionScope.CLASS else None,
                ranges=[function_range],
            )
        )
        function_context = _Context(function=name, class_name=context.class_name, function_scope=scope)
        for decorator in decorators:
            collected.symbol_refs.append(
                SymbolRef(
                    name=decorator.split(".", 1)[0],
                    kind=SymbolRefKind.DECORATOR,
                    range=function_range,
                    owner_function=name,
                    owner_class=context.class_name,
                    full_name=decorator,
                    member_name=decorator.rsplit(".", 1)[-1] if "." in decorator else None,
                )
            )
        for param_name, param_node in _parameters(source, node):
            collected.variables.append(
                VariableSymbol(
                    name=param_name,
                    scope=VariableScope.LOCAL,
                    range=_range(param_node),
                    owner_function=name,
                    owner_class=context.class_name,
                )
            )
        collected.symbol_refs.extend(_function_signature_refs(source, node, function_context))
        block = _first_named_child(node, "block")
        PythonParserService._collect_children(source, block or node, function_context, collected)

    @staticmethod
    def _collect_assignment(source: bytes, node: Node, context: _Context, collected: _Collected) -> bool:
        target = _assignment_target_node(node)
        if target is None:
            return False
        assignment_range = _range(node)
        for raw_name in _extract_assignment_targets(source, target):
            if "." in raw_name:
                object_name, member_name = raw_name.split(".", 1)
                collected.variables.append(
                    VariableSymbol(
                        member_name,
                        VariableScope.INSTANCE,
                        assignment_range,
                        context.function,
                        context.class_name,
                        object_name=object_name,
                        full_name=raw_name,
                    )
                )
                collected.symbol_refs.append(
                    SymbolRef(
                        name=object_name,
                        kind=SymbolRefKind.ATTRIBUTE_WRITE,
                        range=assignment_range,
                        owner_function=context.function,
                        owner_class=context.class_name,
                        object_name=object_name,
                        member_name=member_name,
                        full_name=raw_name,
                    )
                )
            else:
                scope = VariableScope.GLOBAL
                if context.function:
                    scope = VariableScope.LOCAL
                elif context.class_name:
                    scope = VariableScope.CLASS
                collected.variables.append(
                    VariableSymbol(raw_name, scope, assignment_range, context.function, context.class_name)
                )
        return True

    @staticmethod
    def _merge_overloads(functions: list[FileFunction]) -> list[FileFunction]:
        result: list[FileFunction] = []
        overloads: dict[tuple[str, FunctionScope, str | None, str | None], list[FileFunction]] = {}
        for function in functions:
            key = (function.name, function.scope, function.owner_class, function.parent_function)
            if "overload" in function.decorators:
                overloads.setdefault(key, []).append(function)
                continue
            previous = overloads.pop(key, [])
            if previous:
                ranges = [item.ranges[0] if item.ranges else item.range for item in previous]
                ranges.extend(function.ranges or [function.range])
                merged_range = Range(
                    start=min(item.start for item in ranges),
                    end=max(item.end for item in ranges),
                )
                result.append(
                    FileFunction(
                        name=function.name,
                        range=merged_range,
                        scope=function.scope,
                        decorators=function.decorators,
                        parent_function=function.parent_function,
                        owner_class=function.owner_class,
                        ranges=ranges,
                        id=_symbol_id("function", function.name, merged_range, function.parent_function, function.owner_class),
                    )
                )
            else:
                result.append(function)
        for remaining in overloads.values():
            result.extend(remaining)
        return result
