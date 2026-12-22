"""Test coverage rules."""

from __future__ import annotations

from collections.abc import Iterable

import networkx as nx

from ..model import Category, Finding, Origin, Severity
from .registry import Context, RuleSpec, rule

_MIN_LINES = 20


@rule(
    RuleSpec(
        "SNT-TS001", "Low test coverage", Category.TESTING, Severity.LOW, Origin.DETERMINISTIC,
        "The coverage report in the repository shows this file below the limit.",
        "Behaviour without tests can break without anyone noticing.",
        "Cover the branches with the highest complexity first.",
        (), "coverage_percent",
    )
)  # fmt: skip
def low_coverage(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    if context.coverage is None:
        return
    limit = context.config.thresholds.coverage_percent
    for module in context.sources:
        covered, total = context.coverage.files.get(module.path, (0, 0))
        if total >= _MIN_LINES and 100 * covered / total < limit:
            percent = round(100 * covered / total, 1)
            yield spec.finding(
                module.path, 1, 1,
                f"{percent:g}% of {total} lines are covered; the limit is {limit}%.",
                symbol="file", data={"value": percent, "limit": limit},
            )  # fmt: skip


@rule(
    RuleSpec(
        "SNT-TS002", "Complex file not reached by tests", Category.TESTING, Severity.LOW,
        Origin.HEURISTIC,
        "No test file imports this one, directly or through other files, and it has complex functions.",
        "Complex code is where tests pay off most. Tests that use a running server or a subprocess "
        "cannot be seen this way.",
        "Add a test that exercises the most complex function.",
        (), None, 0.6,
    )
)  # fmt: skip
def unreached_by_tests(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    tests = [m.path for m in context.modules if m.is_test]
    if context.coverage is not None:
        return  # measured coverage beats inference
    reached = set(tests)
    for path in tests:
        reached |= nx.descendants(context.graph.graph, path)
    for module in context.sources:
        peak = max((f.metrics.cyclomatic for f in module.functions), default=0)
        if module.path not in reached and peak > context.config.thresholds.cyclomatic:
            yield spec.finding(
                module.path, 1, 1,
                f"No test imports this file, and its peak complexity is {peak}.", symbol="file",
                data={"value": peak},
            )  # fmt: skip
