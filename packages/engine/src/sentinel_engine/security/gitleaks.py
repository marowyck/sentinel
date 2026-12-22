from __future__ import annotations

import json
import tempfile
from pathlib import Path

from ..model import Finding
from ..rules.security import SECRET
from .runner import execute, relative

NAME = "gitleaks"
_CONFIG = "[extend]\nuseDefault = true\n[allowlist]\npaths = ['''node_modules/''']\n"


def version(binary: str) -> str:
    return execute([binary, "version"], (0,), 30).strip()


def scan(binary: str, root: Path) -> list[Finding]:
    with tempfile.TemporaryDirectory(prefix="sentinel-gitleaks-") as directory:
        # Our own config and ignore path, so the repository cannot silence the scan.
        config, report = Path(directory, "config.toml"), Path(directory, "report.json")
        config.write_text(_CONFIG, "utf-8")
        execute(
            [binary, "dir", str(root), "--config", str(config), "--gitleaks-ignore-path", directory,
             "--report-format", "json", "--report-path", str(report), "--redact=100",
             "--no-banner", "--exit-code", "0"],
            (0,),
        )  # fmt: skip
        rows = json.loads(report.read_text("utf-8") or "[]") or []
    return [_finding(root, row) for row in rows]


def _finding(root: Path, row: dict) -> Finding:
    path = relative(root, row["File"])
    start = max(1, int(row.get("StartLine", 1)))
    finding = SECRET.finding(
        path, start, max(start, int(row.get("EndLine", start))),
        f"{row.get('Description', 'Credential pattern')} (rule `{row['RuleID']}`).",
        symbol=f"{row['RuleID']}", evidence=str(row.get("Match", "REDACTED"))[:240],
        data={"external_id": row["RuleID"], "entropy": row.get("Entropy")},
    )  # fmt: skip
    finding.source = NAME
    return finding
