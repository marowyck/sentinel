from __future__ import annotations

import tree_sitter_python
from tree_sitter import Language, Node

from ..model import Import, ImportKind, Module, line_of, text
from .base import LanguageAdapter, Syntax


class PythonAdapter(LanguageAdapter):
    name = "python"
    extensions = (".py", ".pyi")
    syntax = Syntax(
        functions=frozenset({"function_definition"}),
        lambdas=frozenset({"lambda"}),
        classes=frozenset({"class_definition"}),
        conditionals=frozenset({"if_statement"}),
        else_if=frozenset({"elif_clause"}),
        else_clause=frozenset({"else_clause"}),
        loops=frozenset({"for_statement", "while_statement", "for_in_clause"}),
        catches=frozenset({"except_clause"}),
        ternaries=frozenset({"conditional_expression"}),
        switches=frozenset({"match_statement"}),
        cases=frozenset({"case_clause"}),
        logical=frozenset({"boolean_operator"}),
        logical_operators=frozenset({"and", "or"}),
        comments=frozenset({"comment"}),
        atoms=frozenset({"string"}),
        numbers=frozenset({"integer", "float"}),
        calls=frozenset({"call"}),
        members=frozenset({"attribute"}),
        blocks=frozenset({"block"}),
        jumps=frozenset(
            {"return_statement", "raise_statement", "break_statement", "continue_statement"}
        ),
        markup=frozenset(),
        self_names=frozenset({"self", "cls"}),
    )

    def grammar(self) -> Language:
        return Language(tree_sitter_python.language())

    def function_name(self, node: Node) -> str | None:
        return text(node.child_by_field_name("name")) or None

    def parameters(self, node: Node) -> tuple[str, ...]:
        params = node.child_by_field_name("parameters")
        if params is None:
            return ()
        names = [_parameter_name(child) for child in params.named_children]
        return tuple(n for n in names if n and n not in self.syntax.self_names)

    def is_docstring(self, node: Node) -> bool:
        if node.type != "expression_statement" or node.named_child_count != 1:
            return False
        parent = node.parent
        if node.named_children[0].type != "string" or parent is None:
            return False
        if parent.type not in ("module", "block"):
            return False
        first = next((c for c in parent.named_children if c.type != "comment"), None)
        return first is not None and first.id == node.id

    def is_exported(self, node: Node, name: str) -> bool:
        return not name.startswith("_") or name.startswith("__")

    def collect_exports(self, node: Node, module: Module) -> None:
        if node.parent is None or node.parent.type != "module":
            return
        if node.type in ("function_definition", "class_definition"):
            name = text(node.child_by_field_name("name"))
            if not name.startswith("_"):
                module.exports.append(name)

    def collect_imports(self, node: Node, module: Module, in_function: bool) -> None:
        if node.type == "import_statement":
            for child in node.children_by_field_name("name"):
                name = (
                    child.child_by_field_name("name") if child.type == "aliased_import" else child
                )
                kind = _kind(node, in_function)
                module.imports.append(Import(text(name), line_of(node), kind))
        elif node.type == "import_from_statement":
            source = text(node.child_by_field_name("module_name"))
            names = tuple(
                text(c.child_by_field_name("name") if c.type == "aliased_import" else c)
                for c in node.children_by_field_name("name")
            )
            bare = source.lstrip(".")
            module.imports.append(
                Import(
                    bare, line_of(node), _kind(node, in_function), names, len(source) - len(bare)
                )
            )


def _parameter_name(node: Node) -> str:
    if node.type == "identifier":
        return text(node)
    if node.type in ("default_parameter", "typed_default_parameter"):
        return text(node.child_by_field_name("name"))
    if node.type in ("typed_parameter", "list_splat_pattern", "dictionary_splat_pattern"):
        return text(node.named_children[0]) if node.named_children else ""
    return ""


def _kind(node: Node, in_function: bool) -> ImportKind:
    if in_function:
        return ImportKind.LAZY
    parent = node.parent
    while parent is not None:
        if parent.type == "if_statement":
            condition = text(parent.child_by_field_name("condition"))
            if condition.endswith("TYPE_CHECKING"):
                return ImportKind.TYPE
        parent = parent.parent
    return ImportKind.STATIC
