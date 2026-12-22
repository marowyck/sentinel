"""Language-neutral model shared by every rule.

Adapters translate a Tree-sitter tree into these types, so rules never need to
know which language they are looking at.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from tree_sitter import Node


class Severity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class Origin(StrEnum):
    """How a finding was produced. Never blur these in the interface."""

    DETERMINISTIC = "deterministic"
    HEURISTIC = "heuristic"
    AI = "ai"


class Category(StrEnum):
    SMELL = "smell"
    COMPLEXITY = "complexity"
    DUPLICATION = "duplication"
    DEPENDENCY = "dependency"
    ARCHITECTURE = "architecture"
    SECURITY = "security"
    TESTING = "testing"


class ImportKind(StrEnum):
    STATIC = "static"
    TYPE = "type"  # erased at runtime
    LAZY = "lazy"  # inside a function, or import()


@dataclass(slots=True)
class Import:
    specifier: str
    line: int
    kind: ImportKind
    names: tuple[str, ...] = ()
    level: int = 0  # leading dots, Python only
    resolved: list[str] = field(default_factory=list)
    package: str | None = None


@dataclass(slots=True)
class Token:
    type: str
    text: str
    start: int
    end: int
    named: bool


@dataclass(slots=True)
class FunctionMetrics:
    cyclomatic: int = 1
    cognitive: int = 0
    nesting: int = 0
    loc: int = 0
    parameters: int = 0
    max_boolean_operators: int = 0
    longest_branch_chain: int = 0


@dataclass(slots=True)
class Function:
    name: str
    qualname: str
    start: int
    end: int
    node: Node
    owner: str | None
    exported: bool
    params: tuple[str, ...]
    metrics: FunctionMetrics = field(default_factory=FunctionMetrics)


@dataclass(slots=True)
class Class:
    name: str
    start: int
    end: int
    node: Node
    kind: str
    methods: list[Function] = field(default_factory=list)
    loc: int = 0


@dataclass(slots=True)
class Call:
    callee: str
    line: int
    in_function: bool


@dataclass(slots=True)
class Module:
    path: str
    language: str
    source: bytes
    root: Node
    is_test: bool
    has_errors: bool
    functions: list[Function] = field(default_factory=list)
    classes: list[Class] = field(default_factory=list)
    imports: list[Import] = field(default_factory=list)
    exports: list[str] = field(default_factory=list)
    calls: list[Call] = field(default_factory=list)
    tokens: list[Token] = field(default_factory=list)
    boundaries: set[int] = field(default_factory=set)
    code_lines: set[int] = field(default_factory=set)
    comment_lines: int = 0
    maintainability: float = 100.0

    @property
    def loc(self) -> int:
        return len(self.code_lines)

    def lines(self) -> list[str]:
        return self.source.decode("utf-8", "replace").splitlines()

    def snippet(self, start: int, end: int, limit: int = 12) -> str:
        chosen = self.lines()[start - 1 : min(end, start - 1 + limit)]
        return "\n".join(line[:240] for line in chosen)


@dataclass(slots=True)
class Finding:
    rule_id: str
    title: str
    category: Category
    severity: Severity
    origin: Origin
    path: str
    start_line: int
    end_line: int
    message: str
    recommendation: str
    evidence: str = ""
    confidence: float = 1.0
    symbol: str = ""
    source: str = "sentinel"
    references: tuple[str, ...] = ()
    data: dict[str, Any] = field(default_factory=dict)
    fingerprint: str = ""

    def seal(self, occurrence: int = 0) -> None:
        """Identity that survives line shifts, so status carries across analyses."""
        anchor = self.symbol or re.sub(r"\s+", " ", self.evidence).strip()
        raw = f"{self.rule_id}|{self.path}|{anchor}|{occurrence}"
        self.fingerprint = hashlib.sha256(raw.encode()).hexdigest()[:32]


def text(node: Node | None) -> str:
    if node is None or node.text is None:
        return ""
    return node.text.decode("utf-8", "replace")


def line_of(node: Node) -> int:
    return node.start_point[0] + 1


def end_line_of(node: Node) -> int:
    return node.end_point[0] + 1
