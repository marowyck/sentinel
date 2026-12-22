"""Class-level smells and duplication."""

from __future__ import annotations

from collections.abc import Iterable
from itertools import combinations

from ..languages import own_nodes, syntax_for
from ..model import Category, Class, Finding, Module, Origin, Severity, text
from .registry import Context, RuleSpec, escalate, rule

_GOD_WMC = 47  # thresholds from Lanza & Marinescu, "Object-Oriented Metrics in Practice"
_GOD_FOREIGN = 5
_GOD_COHESION = 1 / 3


@rule(
    RuleSpec(
        "SNT-SM009", "Large class", Category.SMELL, Severity.MEDIUM, Origin.DETERMINISTIC,
        "A class exceeds the limit for lines of code or number of methods.",
        "Large classes usually have more than one reason to change.",
        "Extract a class around a group of fields and methods that are used together.",
        ("https://refactoring.com/catalog/extractClass.html",), "class_loc, class_methods",
    )
)  # fmt: skip
def large_class(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    limits = context.config.thresholds
    for module in context.sources:
        for cls in module.classes:
            methods = len(cls.methods)
            if cls.loc <= limits.class_loc and methods <= limits.class_methods:
                continue
            ratio = max(cls.loc / limits.class_loc, methods / limits.class_methods)
            yield spec.finding(
                module.path, cls.start, cls.end,
                f"`{cls.name}` has {cls.loc} lines and {methods} methods; the limits are "
                f"{limits.class_loc} and {limits.class_methods}.",
                symbol=cls.name, evidence=module.snippet(cls.start, cls.end, 6),
                severity=escalate(spec.severity, ratio, 1),
                data={"loc": cls.loc, "methods": methods},
            )  # fmt: skip


@rule(
    RuleSpec(
        "SNT-SM010", "God class", Category.SMELL, Severity.HIGH, Origin.HEURISTIC,
        "A class is complex, has low cohesion and reaches into many other objects, all at once.",
        "It centralises behaviour that belongs elsewhere, so most changes end up touching it.",
        "Move behaviour next to the data it uses, one responsibility at a time.",
        ("https://doi.org/10.1007/3-540-39538-5",), None, 0.75,
    )
)  # fmt: skip
def god_class(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    for module in context.sources:
        for cls in module.classes:
            weight = sum(m.metrics.cyclomatic for m in cls.methods)
            if weight < _GOD_WMC:
                continue
            cohesion, foreign = _cohesion(module, cls)
            if cohesion < _GOD_COHESION and foreign > _GOD_FOREIGN:
                yield spec.finding(
                    module.path, cls.start, cls.end,
                    f"`{cls.name}` has total complexity {weight}, cohesion {cohesion:.2f} and "
                    f"reads {foreign} members of other objects.",
                    symbol=cls.name, evidence=module.snippet(cls.start, cls.end, 6),
                    data={"wmc": weight, "tcc": round(cohesion, 2), "atfd": foreign},
                )  # fmt: skip


def _cohesion(module: Module, cls: Class) -> tuple[float, int]:
    """Tight class cohesion, and distinct members read from other objects."""
    syntax = syntax_for(module.language)
    fields: list[set[str]] = []
    foreign: set[str] = set()
    for method in cls.methods:
        used: set[str] = set()
        for node in own_nodes(module, method.node):
            if node.type not in syntax.members or not node.named_children:
                continue
            subject, member = text(node.named_children[0]), text(node.named_children[-1])
            if subject in syntax.self_names:
                used.add(member)
            elif subject.isidentifier():
                foreign.add(f"{subject}.{member}")
        # Constructors touch everything, and stateless methods say nothing about cohesion.
        if used and method.name not in ("__init__", "constructor"):
            fields.append(used)
    pairs = list(combinations(fields, 2))
    connected = sum(1 for a, b in pairs if a & b)
    return (connected / len(pairs) if pairs else 1.0), len(foreign)


@rule(
    RuleSpec(
        "SNT-DU001", "Duplicated code", Category.DUPLICATION, Severity.MEDIUM, Origin.DETERMINISTIC,
        "Two places contain the same sequence of tokens. Whitespace and comments are ignored.",
        "A fix in one copy is easily missed in the other.",
        "Extract the shared code, unless the copies are expected to diverge.",
        ("https://refactoring.com/catalog/extractFunction.html",),
        "duplicate_tokens, duplicate_lines",
    )
)  # fmt: skip
def textual_duplication(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    return _clones(spec, context, "textual")


@rule(
    RuleSpec(
        "SNT-DU002", "Structurally similar code", Category.DUPLICATION, Severity.LOW,
        Origin.HEURISTIC,
        "Two places have the same shape once names and literals are abstracted away.",
        "The same algorithm written twice can often become one parameterised function.",
        "Compare both places. Unify them only if they represent the same idea.",
        ("https://refactoring.com/catalog/parameterizeFunction.html",),
        "duplicate_tokens, duplicate_lines", 0.6,
    )
)  # fmt: skip
def structural_duplication(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    return _clones(spec, context, "structural")


def _clones(spec: RuleSpec, context: Context, kind: str) -> Iterable[Finding]:
    modules = {m.path: m for m in context.modules}
    for clone in context.duplication.clones:
        if clone.kind != kind:
            continue
        module = modules[clone.right]
        evidence = module.snippet(clone.right_start, clone.right_end)
        yield spec.finding(
            clone.right, clone.right_start, clone.right_end,
            f"{clone.tokens} tokens match {clone.left}:{clone.left_start}-{clone.left_end} "
            f"({clone.similarity:g}% identical).",
            evidence=evidence,
            data={
                "kind": kind, "similarity": clone.similarity, "tokens": clone.tokens,
                "other_path": clone.left, "other_start": clone.left_start,
                "other_end": clone.left_end,
                "other_evidence": modules[clone.left].snippet(clone.left_start, clone.left_end),
            },
        )  # fmt: skip
