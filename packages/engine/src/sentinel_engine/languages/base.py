"""Contract every language adapter fulfils."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass

from tree_sitter import Language, Node, Parser

from ..model import Call, Class, Function, Module, Token, end_line_of, line_of, text


@dataclass(frozen=True, slots=True)
class Syntax:
    """Node type names that metrics and rules need, per language."""

    functions: frozenset[str]
    lambdas: frozenset[str]
    classes: frozenset[str]
    conditionals: frozenset[str]
    else_if: frozenset[str]
    else_clause: frozenset[str]
    loops: frozenset[str]
    catches: frozenset[str]
    ternaries: frozenset[str]
    switches: frozenset[str]
    cases: frozenset[str]
    logical: frozenset[str]
    logical_operators: frozenset[str]
    comments: frozenset[str]
    atoms: frozenset[str]  # nodes treated as one token
    numbers: frozenset[str]
    calls: frozenset[str]
    members: frozenset[str]
    blocks: frozenset[str]
    jumps: frozenset[str]
    markup: frozenset[str]
    self_names: frozenset[str]


class LanguageAdapter(ABC):
    name: str
    extensions: tuple[str, ...]
    syntax: Syntax

    def __init__(self) -> None:
        self._parser = Parser(self.grammar())

    @abstractmethod
    def grammar(self) -> Language: ...

    @abstractmethod
    def function_name(self, node: Node) -> str | None:
        """Name of a function node, or None when it is anonymous."""

    @abstractmethod
    def parameters(self, node: Node) -> tuple[str, ...]: ...

    @abstractmethod
    def collect_imports(self, node: Node, module: Module, in_function: bool) -> None: ...

    @abstractmethod
    def collect_exports(self, node: Node, module: Module) -> None: ...

    @abstractmethod
    def is_exported(self, node: Node, name: str) -> bool: ...

    def is_docstring(self, node: Node) -> bool:
        return False

    def parse(self, path: str, source: bytes, is_test: bool) -> Module:
        root = self._parser.parse(source).root_node
        module = Module(path, self.name, source, root, is_test, root.has_error)
        self._extract(module)
        self._tokenize(module)
        return module

    def _extract(self, module: Module) -> None:
        stack: list[tuple[Node, Class | None, str, bool]] = [(module.root, None, "", False)]
        while stack:
            node, owner, prefix, inside = stack.pop()
            kind = node.type
            if kind in self.syntax.functions or kind in self.syntax.lambdas:
                function = self._function(node, owner, prefix, inside)
                if function:
                    module.functions.append(function)
                    module.boundaries.add(node.id)
                    if owner:
                        owner.methods.append(function)
                    owner, prefix, inside = None, f"{function.qualname}.", True
            elif kind in self.syntax.classes:
                name = text(node.child_by_field_name("name")) or "<anonymous class>"
                owner = Class(name, line_of(node), end_line_of(node), node, kind)
                module.classes.append(owner)
                module.boundaries.add(node.id)
                prefix = f"{prefix}{name}."
            elif kind in self.syntax.calls:
                callee = node.child_by_field_name("function")
                callee = callee or node.child_by_field_name("constructor")
                module.calls.append(Call(text(callee)[:120], line_of(node), inside))
            self.collect_imports(node, module, inside)
            self.collect_exports(node, module)
            stack.extend((child, owner, prefix, inside) for child in reversed(node.children))

    def _function(
        self, node: Node, owner: Class | None, prefix: str, inside: bool
    ) -> Function | None:
        name = self.function_name(node)
        if name is None:
            if inside:
                return None  # folded into the enclosing function
            name = f"callback@{self._callback_label(node)}"
        return Function(
            name=name,
            qualname=f"{prefix}{name}",
            start=line_of(node),
            end=end_line_of(node),
            node=node,
            owner=owner.name if owner else None,
            exported=self.is_exported(node, name),
            params=self.parameters(node),
        )

    def _callback_label(self, node: Node) -> str:
        parent = node.parent
        while parent is not None and parent.type not in self.syntax.calls:
            parent = parent.parent
        if parent is None:
            return "module"
        callee = text(parent.child_by_field_name("function"))
        first = parent.child_by_field_name("arguments")
        label = text(first.named_children[0])[:40] if first and first.named_children else ""
        return f"{callee[:40]}({label})" if "\n" not in label + callee else callee.split("\n")[0]

    def _tokenize(self, module: Module) -> None:
        commented: set[int] = set()
        stack = [module.root]
        while stack:
            node = stack.pop()
            if node.type in self.syntax.comments or self.is_docstring(node):
                commented.update(range(line_of(node), end_line_of(node) + 1))
                continue
            if node.child_count == 0 or node.type in self.syntax.atoms:
                if node.end_byte > node.start_byte:
                    module.tokens.append(
                        Token(
                            node.type, text(node), line_of(node), end_line_of(node), node.is_named
                        )
                    )
                continue
            stack.extend(reversed(node.children))
        for token in module.tokens:
            if token.text.strip():
                module.code_lines.update(range(token.start, token.end + 1))
        module.comment_lines = len(commented - module.code_lines)


def own_nodes(module: Module, root: Node) -> Iterator[Node]:
    """Descendants of `root`, stopping at functions and classes reported separately."""
    stack = list(reversed(root.children))
    while stack:
        node = stack.pop()
        if node.id in module.boundaries:
            continue
        yield node
        stack.extend(reversed(node.children))
