"""Architecture rules: user-defined constraints, plus cautious built-in heuristics."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import asdict
from functools import cache
from pathlib import PurePosixPath
from typing import Any

import pathspec

from ..config import ArchitectureRule
from ..model import Category, Finding, ImportKind, Origin, Severity
from .registry import Context, RuleSpec, declare, rule

CUSTOM = declare(
    RuleSpec(
        "SNT-AR000", "Architecture rule violation", Category.ARCHITECTURE, Severity.MEDIUM,
        Origin.DETERMINISTIC,
        "An import breaks a rule that this project defined for itself.",
        "The team decided on this boundary, so crossing it is a fact and not an opinion.",
        "Route the dependency through an allowed module, or change the rule if the decision changed.",
    )
)  # fmt: skip


@cache
def _matcher(pattern: str) -> pathspec.PathSpec:
    return pathspec.PathSpec.from_lines("gitignore", pattern.split(","))


def evaluate_custom(context: Context) -> tuple[list[Finding], list[dict[str, Any]]]:
    """Findings, and one result per rule so passing rules are visible too."""
    findings: list[Finding] = []
    results = []
    for item in context.config.architecture:
        scope = [m.path for m in context.modules if _matcher(item.source).match_file(m.path)]
        broken = [f for path in scope for f in _violations(item, path, context)]
        findings.extend(broken)
        targets = any(_matcher(item.target).match_file(m.path) for m in context.modules)
        status = "failed" if broken else "passed"
        if not scope or not targets:
            status = "not_applicable"
        results.append(
            {
                **asdict(item),
                "status": status,
                "files_checked": len(scope),
                "violations": len(broken),
            }
        )
    return findings, results


def _violations(item: ArchitectureRule, path: str, context: Context) -> Iterable[Finding]:
    source, target = _matcher(item.source), _matcher(item.target)
    modules = {m.path: m for m in context.modules}
    for _, imported, data in context.graph.graph.out_edges(path, data=True):
        reached = target.match_file(imported)
        if item.condition == "must_not_import":
            broken = reached
        else:
            broken = not reached and not source.match_file(imported)
        if broken:
            finding = CUSTOM.finding(
                path, data["line"], data["line"],
                f"{item.id} ({item.name}): imports `{imported}`.",
                symbol=f"{item.id}|{imported}",
                evidence=modules[path].snippet(data["line"], data["line"]),
                severity=Severity(item.severity),
                data={"rule": item.id, "target": imported},
            )  # fmt: skip
            finding.title = item.name
            yield finding


_DOMAIN = {"domain", "domains", "entities", "core"}
_INFRASTRUCTURE = {"infrastructure", "infra", "persistence", "adapters", "database", "db"}
_DELIVERY = {"controllers", "controller", "routes", "routers", "api", "views", "handlers"}
_INFRA_PACKAGES = {
    "sqlalchemy", "psycopg", "psycopg2", "redis", "boto3", "requests", "httpx", "django",
    "@prisma/client", "typeorm", "mongoose", "pg", "ioredis", "axios", "knex", "sequelize",
}  # fmt: skip


def _layers(path: str) -> set[str]:
    return set(PurePosixPath(path.lower()).parts[:-1])


def _is_domain(path: str) -> bool:
    layers = _layers(path)
    return bool(layers & _DOMAIN) and not layers & (_INFRASTRUCTURE | _DELIVERY)


@rule(
    RuleSpec(
        "SNT-AR001", "Domain depends on an outer layer", Category.ARCHITECTURE, Severity.MEDIUM,
        Origin.HEURISTIC,
        "A file in a folder named like a domain layer imports infrastructure or delivery code.",
        "Domain code that knows its database or web framework is hard to test and to move. Layers "
        "are inferred from folder names, so confirm that this project intends them.",
        "Depend on an interface owned by the domain and implement it outside.",
        ("https://alistair.cockburn.us/hexagonal-architecture/",), None, 0.65,
    )
)  # fmt: skip
def domain_direction(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    for module in context.sources:
        if not _is_domain(module.path):
            continue
        for item in module.imports:
            outer = [t for t in item.resolved if _layers(t) & (_INFRASTRUCTURE | _DELIVERY)]
            target = outer[0] if outer else item.package
            if item.kind == ImportKind.TYPE or not (outer or item.package in _INFRA_PACKAGES):
                continue
            yield spec.finding(
                module.path, item.line, item.line, f"Domain file imports `{target}`.",
                symbol=str(target), evidence=module.snippet(item.line, item.line),
                data={"target": target},
            )  # fmt: skip


_CONTROLLER = re.compile(r"(controllers?|routers?|routes?|views?|handlers?)(\.|/|$)", re.I)


@rule(
    RuleSpec(
        "SNT-AR002", "Controller with heavy logic", Category.ARCHITECTURE, Severity.LOW,
        Origin.HEURISTIC,
        "A function in a controller, route or view file has many branches.",
        "Business rules in the delivery layer can only be tested through it.",
        "Keep request handling here and move the decisions into a service or domain function.",
        (), "controller_cyclomatic", 0.6,
    )
)  # fmt: skip
def fat_controller(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    limit = context.config.thresholds.controller_cyclomatic
    for module in context.sources:
        if not _CONTROLLER.search(module.path) or module.path.endswith(("x",)):
            continue
        for function in module.functions:
            if function.metrics.cyclomatic > limit:
                yield spec.finding(
                    module.path, function.start, function.end,
                    f"`{function.qualname}` has {function.metrics.cyclomatic} paths in a delivery "
                    f"file; the limit is {limit}.",
                    symbol=function.qualname,
                    evidence=module.snippet(function.start, function.end),
                )  # fmt: skip


_FEATURE_ROOTS = ("features", "modules", "domains", "packages", "apps")


@rule(
    RuleSpec(
        "SNT-AR003", "Import into another module's internals", Category.ARCHITECTURE,
        Severity.LOW, Origin.HEURISTIC,
        "Code under one feature folder imports a deep file of a sibling feature.",
        "Reaching past a module's entry point couples both to its internal layout.",
        "Import from the sibling's public entry point, or move the shared part out.",
        (), None, 0.55,
    )
)  # fmt: skip
def cross_feature(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    paths = set(context.graph.graph)
    for module in context.sources:
        own = _feature(module.path)
        if own is None:
            continue
        for _, target, data in context.graph.graph.out_edges(module.path, data=True):
            other = _feature(target)
            if other is None or other == own or other[0] != own[0]:
                continue
            base = "/".join(other)
            entries = {f"{base}/{n}" for n in ("index.ts", "index.tsx", "index.js", "__init__.py")}
            if entries & paths and target not in entries:
                yield spec.finding(
                    module.path, data["line"], data["line"],
                    f"`{own[1]}` imports `{target}` instead of the entry point of `{other[1]}`.",
                    symbol=target, evidence=module.snippet(data["line"], data["line"]),
                )  # fmt: skip


def _feature(path: str) -> tuple[str, str] | None:
    parts = PurePosixPath(path).parts
    for index, part in enumerate(parts[:-2]):
        if part in _FEATURE_ROOTS:
            return "/".join(parts[: index + 1]), parts[index + 1]
    return None


_HARD_TO_REPLACE = re.compile(
    r"^(new\s+)?(PrismaClient|Redis|Pool|MongoClient|create_engine|boto3\.(client|resource)|"
    r"psycopg2?\.connect|redis\.Redis|DataSource|Sequelize)$"
)


@rule(
    RuleSpec(
        "SNT-AR004", "Connection created on import", Category.ARCHITECTURE, Severity.LOW,
        Origin.HEURISTIC,
        "A database, cache or cloud client is created at module level in a file that also holds logic.",
        "Importing the file connects to the outside world, which makes it hard to test alone.",
        "Create the client in a composition root and pass it in.",
        (), None, 0.6,
    )
)  # fmt: skip
def import_side_effect(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    for module in context.sources:
        if len(module.functions) < 3:
            continue  # a small module whose job is to own the client is fine
        for call in module.calls:
            if not call.in_function and _HARD_TO_REPLACE.match(call.callee):
                yield spec.finding(
                    module.path, call.line, call.line,
                    f"`{call.callee}` runs when this file is imported.", symbol=call.callee,
                    evidence=module.snippet(call.line, call.line),
                )  # fmt: skip


def layout(context: Context) -> dict[str, Any]:
    """Observed organisation. Describes folders and never claims an architecture style."""
    observed = {"domain": 0, "infrastructure": 0, "delivery": 0}
    for module in context.sources:
        layers = _layers(module.path)
        observed["domain"] += bool(layers & _DOMAIN)
        observed["infrastructure"] += bool(layers & _INFRASTRUCTURE)
        observed["delivery"] += bool(layers & _DELIVERY)
    features = {f for m in context.sources for f in [_feature(m.path)] if f}
    return {"layers": observed, "features": sorted("/".join(f) for f in features)}
