from __future__ import annotations

import json
import tempfile
from collections.abc import Iterable
from pathlib import Path

from ..inventory import line_naming
from ..model import Finding, Severity
from ..rules.security import VULNERABLE_DEPENDENCY
from .runner import execute, relative

NAME = "osv-scanner"
_NO_PACKAGES = 128
_BANDS = ((9.0, Severity.CRITICAL), (7.0, Severity.HIGH), (4.0, Severity.MEDIUM))


def version(binary: str) -> str:
    first = execute([binary, "--version"], (0,), 30).strip().splitlines()[0]
    return first.split()[-1]


def scan(binary: str, root: Path) -> list[Finding]:
    """Reads lockfiles and queries api.osv.dev with package names and versions only."""
    with tempfile.TemporaryDirectory(prefix="sentinel-osv-") as directory:
        config = Path(directory, "config.toml")
        config.write_text("", "utf-8")
        output = execute(
            [binary, "scan", "source", "--recursive", "--format", "json", "--config", str(config),
             "--no-call-analysis=all", "--no-resolve", "--no-ignore", str(root)],
            (0, 1, _NO_PACKAGES),
        )  # fmt: skip
    if not output.strip():
        return []
    return list(_findings(root, json.loads(output)))


def _findings(root: Path, report: dict) -> Iterable[Finding]:
    for result in report.get("results") or []:
        path = relative(root, result["source"]["path"])
        for package in result.get("packages") or []:
            name, installed = package["package"]["name"], package["package"]["version"]
            line = line_naming(root / path, name, installed)
            advisories = {v["id"]: v for v in package.get("vulnerabilities") or []}
            for group in package.get("groups") or []:
                yield _finding(path, line, package["package"], group, advisories)


def _finding(
    path: str, line: int, package: dict, group: dict, advisories: dict[str, dict]
) -> Finding:
    identifier = group["ids"][0]
    advisory = advisories.get(identifier, {})
    aliases = [a for a in group.get("aliases") or [] if a != identifier]
    score = float(group.get("max_severity") or 0)
    severity = next((level for limit, level in _BANDS if score >= limit), Severity.LOW)
    if not score:
        severity = Severity.MEDIUM  # unrated is not the same as harmless
    fixed = _fixed_versions(advisory, package["name"])
    name = f"{package['name']}@{package['version']}"
    finding = VULNERABLE_DEPENDENCY.finding(
        path, line, line, f"{name}: {advisory.get('summary') or identifier}",
        symbol=f"{name}|{identifier}", evidence=name, severity=severity,
        data={
            "external_id": identifier, "aliases": aliases, "cvss": score or None,
            "package": package["name"], "version": package["version"], "fixed": fixed,
        },
    )  # fmt: skip
    if fixed:
        finding.recommendation = (
            f"Upgrade {package['name']} to a fixed version ({', '.join(fixed)}) and check the "
            "advisory for the affected functions."
        )
    finding.references = (f"https://osv.dev/vulnerability/{identifier}",)
    finding.source = NAME
    return finding


def _fixed_versions(advisory: dict, name: str) -> list[str]:
    fixed = {
        event["fixed"]
        for affected in advisory.get("affected") or []
        if (affected.get("package") or {}).get("name") == name
        for span in affected.get("ranges") or []
        if span.get("type") != "GIT"
        for event in span.get("events") or []
        if "fixed" in event
    }
    return sorted(fixed)
