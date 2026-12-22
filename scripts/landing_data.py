"""Reduce one real analysis to what the landing page needs. Run by self-scan.sh."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from sentinel_engine.config import Thresholds, load
from sentinel_engine.pipeline import Options, analyse
from sentinel_engine.rules import specs
from sentinel_engine.score import (
    HALF_POINTS,
    HEURISTIC_FACTOR,
    SEVERITY_POINTS,
    WEIGHTS,
)

ORDER = ("critical", "high", "medium", "low", "info")
EXAMPLES = 4
SNIPPET_LINES = 14


def main(root: Path, commit: str, date: str) -> None:
    result = analyse(root, load(root), Options())
    findings = result["findings"]
    json.dump(
        {
            "commit": commit,
            "date": date,
            "engine_version": result["engine_version"],
            "score": result["score"],
            "summary": result["summary"],
            "severity": {name: count(findings, "severity", name) for name in ORDER},
            "origin": {
                o: count(findings, "origin", o) for o in ("deterministic", "heuristic")
            },
            "tools": result["tools"],
            "graph": result["graph"],
            "worst": worst_by_file(findings),
            "examples": examples(root, findings),
            "rules": [
                {
                    k: spec.to_dict()[k]
                    for k in ("id", "name", "category", "severity", "origin")
                }
                for spec in specs()
            ],
            "thresholds": {
                name: getattr(Thresholds(), name) for name in Thresholds.__slots__
            },
            "score_method": {
                "weights": WEIGHTS,
                "severity_points": SEVERITY_POINTS,
                "half_points": HALF_POINTS,
                "heuristic_factor": HEURISTIC_FACTOR,
            },
        },
        sys.stdout,
        indent=1,
        sort_keys=True,
    )


def count(findings: list[dict], field: str, value: str) -> int:
    return sum(1 for finding in findings if finding[field] == value)


def worst_by_file(findings: list[dict]) -> dict[str, str]:
    worst: dict[str, str] = {}
    for finding in sorted(findings, key=lambda f: ORDER.index(f["severity"])):
        if finding["path"]:
            worst.setdefault(finding["path"], finding["severity"])
    return worst


def examples(root: Path, findings: list[dict]) -> list[dict]:
    """One finding per rule, worst first, with the lines it points at."""
    chosen: dict[str, dict] = {}
    for finding in sorted(
        findings, key=lambda f: (ORDER.index(f["severity"]), f["path"])
    ):
        if finding["start_line"] and finding["path"].endswith((".py", ".ts", ".tsx")):
            chosen.setdefault(finding["rule_id"], finding)
    fields = ("rule_id", "title", "severity", "origin", "path", "start_line", "end_line",
              "message", "recommendation", "symbol")  # fmt: skip
    output = []
    for finding in list(chosen.values())[:EXAMPLES]:
        lines = (root / finding["path"]).read_text("utf-8").splitlines()
        first = finding["start_line"]
        output.append(
            {name: finding[name] for name in fields}
            | {"lines": lines[first - 1 : first - 1 + SNIPPET_LINES]}
        )
    return output


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
