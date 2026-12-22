from __future__ import annotations

import tree_sitter_javascript
import tree_sitter_typescript
from tree_sitter import Language, Node

from ..model import Import, ImportKind, Module, line_of, text
from .base import LanguageAdapter, Syntax

_SYNTAX = Syntax(
    functions=frozenset(
        {"function_declaration", "generator_function_declaration", "method_definition"}
    ),
    lambdas=frozenset({"arrow_function", "function_expression", "generator_function"}),
    classes=frozenset({"class_declaration", "abstract_class_declaration", "class"}),
    conditionals=frozenset({"if_statement"}),
    else_if=frozenset(),
    else_clause=frozenset({"else_clause"}),
    loops=frozenset({"for_statement", "for_in_statement", "while_statement", "do_statement"}),
    catches=frozenset({"catch_clause"}),
    ternaries=frozenset({"ternary_expression"}),
    switches=frozenset({"switch_statement"}),
    cases=frozenset({"switch_case"}),
    logical=frozenset({"binary_expression"}),
    logical_operators=frozenset({"&&", "||", "??"}),
    comments=frozenset({"comment", "html_comment"}),
    atoms=frozenset({"string", "regex"}),
    numbers=frozenset({"number"}),
    calls=frozenset({"call_expression", "new_expression"}),
    members=frozenset({"member_expression"}),
    blocks=frozenset({"statement_block"}),
    jumps=frozenset(
        {"return_statement", "throw_statement", "break_statement", "continue_statement"}
    ),
    markup=frozenset({"jsx_element", "jsx_self_closing_element"}),
    self_names=frozenset({"this"}),
)


# What can sit between `export` and a function: `export const f = ((x) => x) as F`.
_BETWEEN_EXPORT = frozenset(
    {"variable_declarator", "lexical_declaration", "variable_declaration", "as_expression",
     "satisfies_expression", "parenthesized_expression", "non_null_expression"}
)  # fmt: skip


class JavaScriptAdapter(LanguageAdapter):
    name = "javascript"
    extensions = (".js", ".jsx", ".mjs", ".cjs")
    syntax = _SYNTAX

    def grammar(self) -> Language:
        return Language(tree_sitter_javascript.language())

    def function_name(self, node: Node) -> str | None:
        own = text(node.child_by_field_name("name"))
        if own:
            return own
        parent = node.parent
        while parent is not None and parent.type in (
            "parenthesized_expression",
            "as_expression",
            "satisfies_expression",
        ):
            parent = parent.parent
        if parent is None:
            return None
        if parent.type == "variable_declarator":
            return text(parent.child_by_field_name("name")) or None
        if parent.type in ("public_field_definition", "field_definition"):
            name = parent.child_by_field_name("name") or parent.child_by_field_name("property")
            return text(name) or None
        if parent.type == "pair":
            return text(parent.child_by_field_name("key")).strip("'\"") or None
        if parent.type == "assignment_expression":
            return text(parent.child_by_field_name("left")).split(".")[-1] or None
        return "default" if parent.type == "export_statement" else None

    def parameters(self, node: Node) -> tuple[str, ...]:
        params = node.child_by_field_name("parameters")
        if params is None:
            single = node.child_by_field_name("parameter")
            return (text(single),) if single else ()
        names = []
        for child in params.named_children:
            if child.type == "comment":
                continue
            pattern = child.child_by_field_name("pattern") or child.child_by_field_name("left")
            name = text(pattern or child)
            if name != "this":
                names.append(name[:60])
        return tuple(names)

    def is_exported(self, node: Node, name: str) -> bool:
        parent = node.parent
        while parent is not None and parent.type in _BETWEEN_EXPORT:
            parent = parent.parent
        return parent is not None and parent.type == "export_statement"

    def collect_exports(self, node: Node, module: Module) -> None:
        if node.type != "export_statement":
            return
        if any(child.type == "default" for child in node.children):
            module.exports.append("default")
        declaration = node.child_by_field_name("declaration")
        if declaration is not None:
            name = text(declaration.child_by_field_name("name"))
            declared = [name] if name else []
            declared += [
                text(c.child_by_field_name("name"))
                for c in declaration.named_children
                if c.type == "variable_declarator"
            ]
            module.exports.extend(declared)
        for clause in node.named_children:
            if clause.type == "export_clause":
                module.exports.extend(
                    text(s.child_by_field_name("alias") or s.child_by_field_name("name"))
                    for s in clause.named_children
                )

    def collect_imports(self, node: Node, module: Module, in_function: bool) -> None:
        if node.type in ("import_statement", "export_statement"):
            source = node.child_by_field_name("source")
            if source is not None:
                typed = any(child.type == "type" for child in node.children)
                kind = ImportKind.TYPE if typed else ImportKind.STATIC
                names = _imported_names(node)
                module.imports.append(Import(_unquote(source), line_of(node), kind, names))
        elif node.type == "call_expression":
            callee = node.child_by_field_name("function")
            arguments = node.child_by_field_name("arguments")
            if callee is None or arguments is None or not arguments.named_children:
                return
            first = arguments.named_children[0]
            if first.type != "string":
                return
            if callee.type == "import":
                module.imports.append(Import(_unquote(first), line_of(node), ImportKind.LAZY))
            elif text(callee) == "require":
                kind = ImportKind.LAZY if in_function else ImportKind.STATIC
                module.imports.append(Import(_unquote(first), line_of(node), kind))


class TypeScriptAdapter(JavaScriptAdapter):
    name = "typescript"
    extensions = (".ts", ".mts", ".cts")

    def grammar(self) -> Language:
        return Language(tree_sitter_typescript.language_typescript())


class TsxAdapter(JavaScriptAdapter):
    name = "typescript"
    extensions = (".tsx",)

    def grammar(self) -> Language:
        return Language(tree_sitter_typescript.language_tsx())


def _unquote(node: Node) -> str:
    return text(node).strip("'\"`")


def _imported_names(node: Node) -> tuple[str, ...]:
    names: list[str] = []
    stack = [c for c in node.named_children if c.type in ("import_clause", "export_clause")]
    while stack:
        current = stack.pop()
        if current.type in ("import_specifier", "export_specifier"):
            names.append(text(current.child_by_field_name("name")))
        elif current.type == "identifier":
            names.append("default")
        elif current.type == "namespace_import":
            names.append("*")
        else:
            stack.extend(current.named_children)
    return tuple(names)
