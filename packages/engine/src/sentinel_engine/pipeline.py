"""One analysis, from a directory on disk to a serialisable result."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Collection
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from . import __version__, coverage, duplication, graph, inventory, metrics, score, security
from .config import Config, load
from .languages import adapter_for
from .model import Finding, Module, Severity
from .resolve import resolve_all
from .rules import Context, architecture, run

STAGES = (
    "inventory", "parsing", "dependencies", "duplication", "rules", "security", "scoring",
)  # fmt: skip
Progress = Callable[[str, int], None]
_SEVERITY_ORDER = {s: i for i, s in enumerate(Severity)}
_MAX_STORED_SOURCE = 200_000
_REDACTED = "[hidden: secret]"
_QUOTED = re.compile(r"""["'`]([^"'`]{8,})["'`]""")


@dataclass(slots=True)
class Options:
    security: bool = True
    suppressed: Collection[str] = ()  # fingerprints that must not affect the score
    sources: bool = False  # include redacted source of files with findings


def analyse(
    root: Path,
    config: Config | None = None,
    options: Options | None = None,
    progress: Progress = lambda stage, percent: None,
) -> dict[str, Any]:
    root = root.resolve()
    config = config or load(root)
    options = options or Options()
    progress("inventory", 5)
    found = inventory.take(root, config)
    progress("parsing", 15)
    modules = _parse(root, found)
    progress("dependencies", 40)
    resolve_all(root, modules, found)
    dependencies = graph.build(modules)
    progress("duplication", 50)
    clones = duplication.detect(modules, config.thresholds)
    progress("rules", 60)
    covered = coverage.find(root, {m.path for m in modules})
    context = Context(root, config, found, modules, dependencies, clones, covered)
    findings = run(context)
    broken, architecture_results = architecture.evaluate_custom(context)
    if architecture.CUSTOM.id not in config.disabled_rules:
        findings.extend(broken)
    progress("security", 75)
    tools = security.scan(root, options.security)
    ignored = inventory.excluded(config)
    for tool in tools:
        tool.findings = [f for f in tool.findings if not ignored.match_file(f.path)]
    disabled = config.disabled_rules
    findings.extend(f for t in tools for f in t.findings if f.rule_id not in disabled)
    progress("scoring", 95)
    findings = _seal(findings)
    result = _result(context, findings, tools, architecture_results, options)
    if options.sources:
        result["sources"] = _sources(findings, modules)
    return _redact(result, findings, root)


def _parse(root: Path, found: inventory.Inventory) -> list[Module]:
    modules = []
    skipped = {item["path"] for item in found.skipped}
    for path in found.files:
        adapter = adapter_for(path)
        if adapter is None or path in skipped:
            continue
        module = adapter.parse(path, (root / path).read_bytes(), inventory.is_test(path))
        metrics.measure(module)
        modules.append(module)
    return modules


def _sources(findings: list[Finding], modules: list[Module]) -> dict[str, str]:
    wanted = {f.path for f in findings}
    return {
        m.path: m.source.decode("utf-8", "replace").replace("\x00", "")
        for m in modules
        if m.path in wanted and len(m.source) <= _MAX_STORED_SOURCE
    }


def _redact(result: Any, findings: list[Finding], root: Path) -> Any:
    """Remove secrets from everything that is stored: snippets, names and messages."""
    secrets = _secret_strings(findings, root)
    if not secrets:
        return result
    longest_first = sorted(secrets, key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(secret) for secret in longest_first))
    return _replace(result, pattern)


def _secret_strings(findings: list[Finding], root: Path) -> set[str]:
    """Whole lines that hold a secret, plus each quoted value in them."""
    found: set[str] = set()
    for finding in findings:
        if finding.source != "gitleaks":
            continue
        lines = (root / finding.path).read_text("utf-8", "replace").splitlines()
        for line in lines[finding.start_line - 1 : finding.end_line]:
            values = _QUOTED.findall(line)
            found.update(text for text in (line.strip()[:200], *values) if len(text) >= 8)
    return found


def _replace(value: Any, pattern: re.Pattern[str]) -> Any:
    if isinstance(value, str):
        return pattern.sub(_REDACTED, value)
    if isinstance(value, dict):
        return {key: _replace(item, pattern) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_replace(item, pattern) for item in value]
    return value


def _seal(findings: list[Finding]) -> list[Finding]:
    seen: Counter[tuple[str, str, str]] = Counter()
    ordered = sorted(findings, key=lambda f: (f.path, f.start_line, f.rule_id, f.symbol))
    for finding in ordered:
        key = (finding.rule_id, finding.path, finding.symbol or finding.evidence)
        finding.seal(seen[key])
        seen[key] += 1
    unique = {f.fingerprint: f for f in ordered}
    return sorted(
        unique.values(), key=lambda f: (_SEVERITY_ORDER[f.severity], f.path, f.start_line)
    )


def _result(
    context: Context,
    findings: list[Finding],
    tools: list[security.ToolRun],
    architecture_results: list[dict[str, Any]],
    options: Options,
) -> dict[str, Any]:
    sources = context.sources
    loc = sum(m.loc for m in sources)
    duplicated = sum(len(lines) for lines in context.duplication.duplicated_lines.values())
    duplicated_percent = round(100 * duplicated / loc, 1) if loc else 0.0
    functions = [f for m in sources for f in m.functions]
    counted = [f for f in findings if f.fingerprint not in options.suppressed]
    percent = context.coverage.percent if context.coverage else None
    return {
        "engine_version": __version__,
        "inventory": asdict(context.inventory),
        "summary": {
            "files": len(context.inventory.files),
            "analysed_files": len(context.modules),
            "source_files": len(sources),
            "test_files": len(context.inventory.test_files),
            "loc": loc,
            "functions": len(functions),
            "classes": sum(len(m.classes) for m in sources),
            "average_cyclomatic": _average([f.metrics.cyclomatic for f in functions]),
            "average_cognitive": _average([f.metrics.cognitive for f in functions]),
            "max_cyclomatic": max((f.metrics.cyclomatic for f in functions), default=0),
            "duplicated_percent": duplicated_percent,
            "coverage_percent": percent,
            "cycles": len(context.graph.cycles),
        },
        "score": score.compute(counted, loc, duplicated_percent, percent, tools),
        "findings": [asdict(f) for f in findings],
        "files": [_file(m, context) for m in context.modules],
        "graph": context.graph.to_dict(),
        "architecture": {"rules": architecture_results, "layout": architecture.layout(context)},
        "tools": [t.to_dict() for t in tools],
        "coverage_report": context.coverage.report if context.coverage else None,
        "partial": any(t.status in ("failed", "unavailable") for t in tools),
        "limitations": _limitations(context, tools),
        "thresholds": asdict(context.config.thresholds),
    }


def _average(values: list[int]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def _file(module: Module, context: Context) -> dict[str, Any]:
    duplicated = context.duplication.duplicated_lines.get(module.path, set())
    covered = context.coverage.files.get(module.path) if context.coverage else None
    return {
        "path": module.path,
        "language": module.language,
        "test": module.is_test,
        "loc": module.loc,
        "comment_lines": module.comment_lines,
        "maintainability": module.maintainability,
        "duplicated_lines": len(duplicated),
        "coverage": round(100 * covered[0] / covered[1], 1) if covered and covered[1] else None,
        "cyclomatic": sum(f.metrics.cyclomatic for f in module.functions),
        "classes": [
            {"name": c.name, "line": c.start, "loc": c.loc, "methods": len(c.methods)}
            for c in module.classes
        ],
        "functions": [
            {"name": f.qualname, "line": f.start, **asdict(f.metrics)} for f in module.functions
        ],
        "exports": module.exports,
        "calls": len(module.calls),
        "parse_errors": module.has_errors,
    }


def _limitations(context: Context, tools: list[security.ToolRun]) -> list[str]:
    notes = [
        "Static analysis only: the repository's code was never executed.",
        "Imports built at runtime and dependency injection by name are not visible in the graph.",
    ]
    broken = [m.path for m in context.modules if m.has_errors]
    if broken:
        notes.append(f"{len(broken)} file(s) have syntax the parser could not fully read.")
    if context.inventory.skipped:
        notes.append(
            f"{len(context.inventory.skipped)} file(s) were skipped by size, type or config."
        )
    supported = {"TypeScript", "JavaScript", "Python", "CSS", "SCSS", "HTML", "SQL", "Shell"}
    others = [name for name in context.inventory.languages if name not in supported]
    if others:
        notes.append(f"Not analysed structurally: {', '.join(others)}.")
    if context.coverage is None:
        notes.append("No coverage report was found, so test coverage is unknown.")
    for tool in tools:
        if tool.status != "completed":
            notes.append(f"{tool.tool} did not run ({tool.reason}); its results are missing.")
    return notes
