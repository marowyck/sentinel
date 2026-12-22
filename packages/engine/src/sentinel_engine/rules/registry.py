"""Rule metadata and registration. Every finding traces back to a RuleSpec."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ..config import Config
from ..coverage import Coverage
from ..duplication import DuplicationReport
from ..graph import DependencyGraph
from ..inventory import Inventory
from ..model import Category, Finding, Module, Origin, Severity


@dataclass(frozen=True, slots=True)
class RuleSpec:
    id: str
    name: str
    category: Category
    severity: Severity
    origin: Origin
    description: str
    rationale: str
    recommendation: str
    references: tuple[str, ...] = ()
    threshold: str | None = None
    confidence: float = 1.0

    def finding(
        self,
        path: str,
        start: int,
        end: int,
        message: str,
        *,
        symbol: str = "",
        evidence: str = "",
        severity: Severity | None = None,
        confidence: float | None = None,
        data: dict[str, Any] | None = None,
    ) -> Finding:
        return Finding(
            rule_id=self.id,
            title=self.name,
            category=self.category,
            severity=severity or self.severity,
            origin=self.origin,
            path=path,
            start_line=start,
            end_line=end,
            message=message,
            recommendation=self.recommendation,
            evidence=evidence,
            confidence=self.confidence if confidence is None else confidence,
            symbol=symbol,
            references=self.references,
            data=data or {},
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class Context:
    root: Path
    config: Config
    inventory: Inventory
    modules: Sequence[Module]
    graph: DependencyGraph
    duplication: DuplicationReport
    coverage: Coverage | None = None
    sources: list[Module] = field(init=False)

    def __post_init__(self) -> None:
        self.sources = [m for m in self.modules if not m.is_test]


Check = Callable[[RuleSpec, Context], Iterable[Finding]]
_RULES: dict[str, tuple[RuleSpec, Check | None]] = {}


def rule(spec: RuleSpec) -> Callable[[Check], Check]:
    def register(check: Check) -> Check:
        declare(spec, check)
        return check

    return register


def declare(spec: RuleSpec, check: Check | None = None) -> RuleSpec:
    if spec.id in _RULES:
        raise ValueError(f"duplicate rule id: {spec.id}")
    _RULES[spec.id] = (spec, check)
    return spec


def specs() -> list[RuleSpec]:
    return sorted((spec for spec, _ in _RULES.values()), key=lambda s: s.id)


def run(context: Context) -> list[Finding]:
    findings: list[Finding] = []
    for spec, check in _RULES.values():
        if check and spec.id not in context.config.disabled_rules:
            findings.extend(check(spec, context))
    return findings


def escalate(severity: Severity, value: float, limit: float) -> Severity:
    """One step up when a measurement is at least twice its limit."""
    order = [Severity.LOW, Severity.MEDIUM, Severity.HIGH]
    if value < 2 * limit or severity not in order[:-1]:
        return severity
    return order[order.index(severity) + 1]
