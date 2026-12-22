from __future__ import annotations

import json
from pathlib import Path

from ..model import Finding, Severity
from ..rules.security import CODE_PATTERN
from .runner import ToolError, execute, relative

NAME = "semgrep"
RULES = Path(__file__).with_name("semgrep_rules.yml")
_SEVERITY = {"ERROR": Severity.HIGH, "WARNING": Severity.MEDIUM, "INFO": Severity.LOW}


def version(binary: str) -> str:
    return execute([binary, "--version", "--disable-version-check"], (0,), 60).strip()


def scan(binary: str, root: Path) -> list[Finding]:
    output = execute(
        [binary, "scan", "--config", str(RULES), "--json", "--quiet", "--metrics=off",
         "--disable-version-check", "--no-git-ignore", "--timeout", "10", "--max-memory", "1500",
         "--jobs", "2", "--no-rewrite-rule-ids", str(root)],
        (0, 1),
    )  # fmt: skip
    report = json.loads(output)
    fatal = [e for e in report.get("errors") or [] if e.get("level") == "error"]
    if fatal and not report.get("paths", {}).get("scanned"):
        raise ToolError(str(fatal[0].get("message", "scan failed"))[:300])
    return [_finding(root, row) for row in report["results"]]


def _finding(root: Path, row: dict) -> Finding:
    path = relative(root, row["path"])
    start, end = row["start"]["line"], row["end"]["line"]
    extra, meta = row["extra"], row["extra"].get("metadata") or {}
    lines = (root / path).read_text("utf-8", "replace").splitlines()[start - 1 : end][:12]
    finding = CODE_PATTERN.finding(
        path, start, end, extra["message"].strip(),
        symbol=f"{row['check_id']}|{lines[0].strip()[:120] if lines else ''}",
        evidence="\n".join(line[:240] for line in lines),
        severity=_SEVERITY.get(extra["severity"], Severity.MEDIUM),
        confidence=float(meta.get("confidence_value", CODE_PATTERN.confidence)),
        data={"external_id": row["check_id"], "cwe": meta.get("cwe")},
    )  # fmt: skip
    finding.title = meta.get("title", finding.title)
    finding.recommendation = meta.get("mitigation", finding.recommendation)
    finding.references = tuple(meta.get("references") or finding.references)
    finding.source = NAME
    return finding
