"""Health score. The formula is documented in docs/health-score.md; keep both in step."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from .model import Category, Finding, Origin, Severity
from .security import ToolRun

SEVERITY_POINTS = {
    Severity.CRITICAL: 10.0, Severity.HIGH: 5.0, Severity.MEDIUM: 2.0, Severity.LOW: 0.5,
    Severity.INFO: 0.0,
}  # fmt: skip
HEURISTIC_FACTOR = 0.5
WEIGHTS = {
    "security": 30, "complexity": 20, "smells": 15, "duplication": 10, "dependencies": 10,
    "architecture": 5, "testing": 10,
}  # fmt: skip
# Penalty points per thousand lines at which a component scores 50.
HALF_POINTS = {"security": 5.0, "complexity": 10.0, "smells": 10.0, "dependencies": 5.0,
               "architecture": 5.0}  # fmt: skip
_CATEGORY = {
    "security": Category.SECURITY, "complexity": Category.COMPLEXITY, "smells": Category.SMELL,
    "dependencies": Category.DEPENDENCY, "architecture": Category.ARCHITECTURE,
}  # fmt: skip
_POINTS_PER_DUPLICATED_PERCENT = 5
_CAPS = ((Severity.CRITICAL, 59), (Severity.HIGH, 79))
_GRADES = ((90, "A"), (80, "B"), (70, "C"), (60, "D"), (0, "F"))


@dataclass(slots=True)
class Component:
    name: str
    weight: int
    score: float | None
    detail: str


def penalty(finding: Finding) -> float:
    if finding.origin == Origin.AI:
        return 0.0
    points = SEVERITY_POINTS[finding.severity]
    if finding.origin == Origin.HEURISTIC:
        points *= HEURISTIC_FACTOR * finding.confidence
    return points


def compute(
    findings: Sequence[Finding],
    loc: int,
    duplicated_percent: float,
    coverage_percent: float | None,
    tools: Iterable[ToolRun],
) -> dict[str, Any]:
    if loc == 0:
        return {"value": None, "grade": None, "cap": None, "components": []}
    completed = [t.tool for t in tools if t.status == "completed"]
    components = [
        _density(name, findings, loc, bool(completed) or name != "security") for name in HALF_POINTS
    ]
    components.append(
        Component(
            "duplication", WEIGHTS["duplication"],
            round(max(0.0, 100 - _POINTS_PER_DUPLICATED_PERCENT * duplicated_percent), 1),
            f"{duplicated_percent:g}% of lines are exact duplicates",
        )
    )  # fmt: skip
    components.append(
        Component(
            "testing", WEIGHTS["testing"], coverage_percent,
            "no coverage report found" if coverage_percent is None
            else f"{coverage_percent:g}% of lines are covered",
        )
    )  # fmt: skip
    measured = [c for c in components if c.score is not None]
    weight = sum(c.weight for c in measured)
    value = sum(c.score * c.weight for c in measured if c.score is not None) / weight
    cap = _cap(findings)
    if cap:
        value = min(value, cap["limit"])
    value = round(value)
    grade = next(letter for minimum, letter in _GRADES if value >= minimum)
    return {
        "value": value, "grade": grade, "cap": cap, "components": [asdict(c) for c in components],
    }  # fmt: skip


def _density(name: str, findings: Sequence[Finding], loc: int, measured: bool) -> Component:
    if not measured:
        return Component(name, WEIGHTS[name], None, "no security scanner completed")
    points = sum(penalty(f) for f in findings if f.category == _CATEGORY[name])
    density = points / max(loc / 1000, 1)
    score = round(100 / (1 + density / HALF_POINTS[name]), 1)
    return Component(name, WEIGHTS[name], score, f"{density:.1f} penalty points per 1,000 lines")


def _cap(findings: Sequence[Finding]) -> dict[str, Any] | None:
    """Good averages must not hide a proven serious vulnerability."""
    proven = {
        f.severity
        for f in findings
        if f.category == Category.SECURITY and f.origin == Origin.DETERMINISTIC
    }
    for severity, limit in _CAPS:
        if severity in proven:
            return {"limit": limit, "reason": f"has a {severity} security finding"}
    return None
