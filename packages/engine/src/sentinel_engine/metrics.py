"""Function, class and file metrics. Definitions live in docs/metrics.md."""

from __future__ import annotations

import math
from collections import Counter

from tree_sitter import Node

from .languages import Syntax, syntax_for
from .model import Function, FunctionMetrics, Module, end_line_of, line_of, text


def measure(module: Module) -> None:
    syntax = syntax_for(module.language)
    for function in module.functions:
        function.metrics = _measure_function(module, function, syntax)
    for cls in module.classes:
        cls.loc = _count_lines(module, cls.start, cls.end)
    module.maintainability = _maintainability(module)


def _count_lines(module: Module, start: int, end: int) -> int:
    return sum(1 for line in range(start, end + 1) if line in module.code_lines)


def _measure_function(module: Module, function: Function, syntax: Syntax) -> FunctionMetrics:
    metrics = FunctionMetrics(parameters=len(function.params))
    markup_lines: set[int] = set()
    # (node, cognitive nesting, control depth, is the `if` of an `else if`)
    stack: list[tuple[Node, int, int, bool]] = [
        (child, 0, 0, False) for child in function.node.children
    ]
    while stack:
        node, nesting, depth, chained = stack.pop()
        if node.id in module.boundaries:
            continue
        if node.type in syntax.markup:
            # Markup is layout, not logic: only its first line counts as length.
            markup_lines.update(range(line_of(node) + 1, end_line_of(node) + 1))
        stack.extend(_visit(node, nesting, depth, chained, syntax, metrics))
    lines = range(function.start, function.end + 1)
    nested = [f for f in module.functions if f is not function and _inside(f, function)]
    markup_lines -= {n for f in nested for n in range(f.start, f.end + 1)}
    metrics.loc = sum(1 for n in lines if n in module.code_lines and n not in markup_lines)
    return metrics


def _inside(inner: Function, outer: Function) -> bool:
    return (
        outer.node.start_byte <= inner.node.start_byte
        and inner.node.end_byte <= outer.node.end_byte
    )


Pending = list[tuple[Node, int, int, bool]]


def _visit(
    node: Node, nesting: int, depth: int, chained: bool, syntax: Syntax, metrics: FunctionMetrics
) -> Pending:
    """Count one node and say how its children are nested."""
    kind = node.type
    if kind in syntax.conditionals:
        return _visit_if(node, nesting, depth, chained, syntax, metrics)
    if kind in syntax.else_clause:
        return _visit_else(node, nesting, depth, syntax, metrics)
    if kind in syntax.else_if:
        metrics.cyclomatic += 1
        metrics.cognitive += 1
        nesting, depth = nesting + 1, depth + 1
    elif kind in syntax.loops | syntax.catches | syntax.ternaries | syntax.switches:
        metrics.cyclomatic += kind not in syntax.switches  # a switch counts through its cases
        metrics.cognitive += 1 + nesting
        nesting += 1
        depth += kind not in syntax.ternaries and kind != "for_in_clause"
        metrics.nesting = max(metrics.nesting, depth)
    elif kind in syntax.lambdas:
        nesting += 1
    elif kind in syntax.cases:
        metrics.cyclomatic += 1
    elif _is_logical(node, syntax):
        _count_logical(node, syntax, metrics)
    return [(child, nesting, depth, False) for child in node.children]


def _visit_if(
    node: Node, nesting: int, depth: int, chained: bool, syntax: Syntax, metrics: FunctionMetrics
) -> Pending:
    metrics.cyclomatic += 1
    metrics.cognitive += 1 if chained else 1 + nesting
    level = depth if chained else depth + 1
    metrics.nesting = max(metrics.nesting, level)
    if not chained:
        length = _chain_length(node, syntax)
        metrics.longest_branch_chain = max(metrics.longest_branch_chain, length)
    alternatives = syntax.else_clause | syntax.else_if
    return [
        (c, nesting, level - 1, False) if c.type in alternatives else (c, nesting + 1, level, False)
        for c in node.children
    ]


def _count_logical(node: Node, syntax: Syntax, metrics: FunctionMetrics) -> None:
    metrics.cyclomatic += 1
    if _is_logical(_logical_parent(node), syntax):
        return  # already counted from the top of the expression
    operators = _operators(node, syntax)
    changes = sum(1 for a, b in zip(operators, operators[1:], strict=False) if a != b)
    metrics.cognitive += 1 + changes
    metrics.max_boolean_operators = max(metrics.max_boolean_operators, len(operators))


def _visit_else(
    node: Node, nesting: int, depth: int, syntax: Syntax, metrics: FunctionMetrics
) -> Pending:
    chained = [c for c in node.named_children if c.type in syntax.conditionals]
    if chained and node.named_children[0].id == chained[0].id and node.named_child_count == 1:
        return [(chained[0], nesting, depth + 1, True)]
    if node.parent is not None and node.parent.type in syntax.conditionals:
        metrics.cognitive += 1
    return [(c, nesting + 1, depth + 1, False) for c in node.children]


def _chain_length(node: Node, syntax: Syntax) -> int:
    """Branches in an if / else-if chain, not counting a final else."""
    length = 1 + sum(1 for c in node.children if c.type in syntax.else_if)
    current = node
    while True:
        clause = next((c for c in current.children if c.type in syntax.else_clause), None)
        if clause is None or not clause.named_children:
            return length
        following = clause.named_children[0]
        if following.type not in syntax.conditionals:
            return length
        length += 1
        current = following


def _is_logical(node: Node | None, syntax: Syntax) -> bool:
    if node is None or node.type not in syntax.logical:
        return False
    return text(node.child_by_field_name("operator")) in syntax.logical_operators


def _logical_parent(node: Node) -> Node | None:
    parent = node.parent
    while parent is not None and parent.type == "parenthesized_expression":
        parent = parent.parent
    return parent


def _operators(node: Node, syntax: Syntax) -> list[str]:
    """Logical operators of one expression, in source order."""
    result: list[str] = []
    stack: list[Node | str] = [node]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            result.append(item)
        elif item.type == "parenthesized_expression":
            stack.extend(item.named_children)
        elif _is_logical(item, syntax):
            left, right = item.child_by_field_name("left"), item.child_by_field_name("right")
            operator = text(item.child_by_field_name("operator"))
            stack.extend(part for part in (right, operator, left) if part is not None)
    return result


def _maintainability(module: Module) -> float:
    """Classic Maintainability Index, normalised to 0-100."""
    if not module.tokens or not module.loc:
        return 100.0
    vocabulary: Counter[str] = Counter(token.text for token in module.tokens)
    volume = len(module.tokens) * math.log2(max(len(vocabulary), 2))
    complexity = sum(f.metrics.cyclomatic for f in module.functions) or 1
    raw = 171 - 5.2 * math.log(volume) - 0.23 * complexity - 16.2 * math.log(module.loc)
    return round(max(0.0, min(100.0, raw * 100 / 171)), 1)
