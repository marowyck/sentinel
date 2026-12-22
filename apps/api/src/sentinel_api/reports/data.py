from __future__ import annotations

from typing import Any

from sentinel_engine.rules import specs
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..models import Analysis, AnalysisFinding, now

SEVERITIES = ("critical", "high", "medium", "low", "info")
METHODOLOGY = (
    "Source files are parsed into syntax trees with Tree-sitter. Metrics, dependencies and rules "
    "are computed from those trees. Secrets come from Gitleaks, vulnerable packages from "
    "OSV-Scanner and code patterns from Semgrep with Sentinel's own rules.",
    "Deterministic findings are measurements or exact matches. Heuristic findings are inferences "
    "and carry a confidence below 100%; treat them as leads to check.",
    "The health score weighs security, complexity, code smells, duplication, dependencies, "
    "architecture and test coverage. Components without data are left out, not counted as zero. "
    "AI suggestions never affect it.",
)


def collect(db: Session, analysis: Analysis) -> dict[str, Any]:
    """Uses what this analysis saw, so an old report does not change later."""
    rows = db.scalars(
        select(AnalysisFinding)
        .where(AnalysisFinding.analysis_id == analysis.id)
        .options(joinedload(AnalysisFinding.finding))
    )
    findings = sorted(
        (_finding(row) for row in rows),
        key=lambda f: (SEVERITIES.index(f["severity"]), f["path"], f["start_line"]),
    )
    files = sorted(analysis.files, key=lambda f: -f["cyclomatic"])
    used = {f["rule_id"] for f in findings}
    return {
        "generated_at": now().isoformat(timespec="seconds"),
        "repository": {"name": analysis.repository.name, "url": analysis.repository.url},
        "analysis": {
            "id": str(analysis.id),
            "date": analysis.created_at.isoformat(timespec="seconds"),
            "branch": analysis.branch,
            "commit": analysis.commit_sha,
            "engine_version": analysis.engine_version,
            "partial": analysis.partial,
        },
        "score": analysis.score,
        "summary": analysis.summary,
        "counts": {s: sum(1 for f in findings if f["severity"] == s) for s in SEVERITIES},
        "findings": findings,
        "rules": [s.to_dict() for s in specs() if s.id in used],
        "most_complex_files": [
            {k: f[k] for k in ("path", "loc", "cyclomatic", "maintainability")}
            for f in files[:15] if not f["test"]
        ],
        "cycles": analysis.graph.get("cycles", []),
        "architecture_rules": analysis.architecture.get("rules", []),
        "tools": analysis.tools,
        "thresholds": analysis.thresholds,
        "methodology": METHODOLOGY,
        "limitations": analysis.limitations,
    }  # fmt: skip


def _finding(row: AnalysisFinding) -> dict[str, Any]:
    current = row.finding
    names = ("rule_id", "title", "category", "origin", "source", "status", "recommendation",
             "evidence", "confidence", "references")  # fmt: skip
    seen = ("severity", "path", "start_line", "end_line", "message")
    return {
        "id": str(current.id),
        **{name: getattr(current, name) for name in names},
        **{name: getattr(row, name) for name in seen},
        "first_seen": current.created_at.isoformat(timespec="seconds"),
    }
