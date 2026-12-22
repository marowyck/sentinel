"""Choose the least code that answers the question, and stay inside a token budget."""

from __future__ import annotations

import json
import uuid
from collections import Counter
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Analysis, Finding, Repository, SourceFile
from ..settings import get_settings

_CHARACTERS_PER_TOKEN = 3  # deliberately pessimistic for code
_WRAPPER_CHARACTERS = 200  # tags and the note about omitted lines
_AROUND_FINDING = 40
_LISTED_FINDINGS = 30
_LISTED_FOLDERS = 60


class ContextError(Exception):
    """Message is safe to show to the user."""


@dataclass(slots=True)
class Context:
    prompt: str
    outline: dict[str, Any]
    ranges: dict[str, tuple[int, int]]  # lines the model has seen, to check its answers


def build(
    db: Session, repository: Repository, kind: str, finding_id: uuid.UUID | None, path: str | None
) -> Context:
    analysis = db.scalar(
        select(Analysis)
        .where(Analysis.repository_id == repository.id, Analysis.status == "completed")
        .order_by(Analysis.created_at.desc())
        .limit(1)
    )
    if analysis is None:
        raise ContextError("Analyse this repository before asking for a review.")
    if kind == "finding":
        finding = db.get(Finding, finding_id) if finding_id else None
        if finding is None or finding.repository_id != repository.id:
            raise ContextError("Choose a finding of this repository.")
        return _for_finding(db, analysis, finding)
    if kind == "file":
        return _for_file(db, analysis, path or "")
    return _for_architecture(analysis)


def _for_finding(db: Session, analysis: Analysis, finding: Finding) -> Context:
    facts = {"finding": _facts(finding), "file_metrics": _metrics(analysis, finding.path)}
    source = db.get(SourceFile, (finding.repository_id, finding.path))
    if source is None:
        return _finish("Explain this finding.", facts, "", {finding.path: (1, 1)})
    lines = source.content.splitlines()
    first = max(1, finding.start_line - _AROUND_FINDING)
    last = min(len(lines), finding.end_line + _AROUND_FINDING)
    task = (
        "Explain this finding for the person who has to fix it: whether the code confirms it, "
        "what can go wrong, and how to fix it. Mention other problems only if they are in the "
        "excerpt and matter."
    )
    return _finish(task, facts, finding.path, {}, lines, first, last)


def _for_file(db: Session, analysis: Analysis, path: str) -> Context:
    source = db.get(SourceFile, (analysis.repository_id, path))
    if source is None:
        raise ContextError("Only files with findings are stored. Choose one of them.")
    query = select(Finding).where(
        Finding.repository_id == analysis.repository_id, Finding.path == path,
        Finding.status.in_(("open", "in_progress")),
    )  # fmt: skip
    known = [_facts(f) for f in db.scalars(query.limit(_LISTED_FINDINGS))]
    lines = source.content.splitlines()
    task = (
        "Review this file for readability, separation of responsibilities and problems that the "
        "listed findings do not cover. Do not repeat the listed findings."
    )
    facts = {"file_metrics": _metrics(analysis, path), "known_findings": known}
    return _finish(task, facts, path, {}, lines, 1, len(lines))


def _for_architecture(analysis: Analysis) -> Context:
    """Folder names, counts and cycles. No source code is sent."""
    graph = analysis.graph
    folders: Counter[str] = Counter()
    edges: Counter[tuple[str, str]] = Counter()
    for node in graph["nodes"]:
        folders[node["directory"]] += 1
    for edge in graph["edges"]:
        a = PurePosixPath(edge["source"]).parent.as_posix()
        b = PurePosixPath(edge["target"]).parent.as_posix()
        if a != b:
            edges[a, b] += 1
    central = sorted(graph["nodes"], key=lambda n: -n["centrality"])[:15]
    facts = {
        "folders": dict(folders.most_common(_LISTED_FOLDERS)),
        "folder_dependencies": [
            f"{a} -> {b} ({n})" for (a, b), n in edges.most_common(_LISTED_FOLDERS * 2)
        ],
        "cycles": graph["cycles"][:20],
        "central_files": [{k: n[k] for k in ("id", "fan_in", "fan_out", "loc")} for n in central],
        "architecture_rules": analysis.architecture["rules"],
        "frameworks": analysis.inventory["frameworks"],
    }
    task = (
        "Describe how this project is organised and which dependencies carry the most risk. You "
        "only see folder names and counts, so say what you cannot know from them."
    )
    ranges = {n["id"]: (1, max(n["loc"], 1)) for n in graph["nodes"]}
    return _finish(task, facts, "", ranges)


def _finish(
    task: str,
    facts: dict[str, Any],
    path: str,
    ranges: dict[str, tuple[int, int]],
    lines: list[str] | None = None,
    first: int = 1,
    last: int = 0,
) -> Context:
    head = f"{task}\n\n<facts>\n{json.dumps(facts, indent=1, default=str)}\n</facts>\n"
    budget = get_settings().ai_max_input_tokens * _CHARACTERS_PER_TOKEN - len(head)
    budget -= len(path) + _WRAPPER_CHARACTERS
    if budget < 0:
        raise ContextError("There is too much information about this item to fit one review.")
    code, shown = "", first - 1
    for number in range(first, last + 1):
        numbered = f"{number}\t{(lines or [])[number - 1]}\n"
        if len(code) + len(numbered) > budget:
            break
        code, shown = code + numbered, number
    prompt = head
    if code:
        ranges[path] = (first, shown)
        prompt += f'\n<source path="{path}" lines="{first}-{shown}">\n{code}</source>\n'
        if shown < last:
            prompt += f"\nLines {shown + 1} to {last} were left out to respect the size limit.\n"
    outline = {
        "path": path or None,
        "first_line": first if code else None,
        "last_line": shown if code else None,
        "omitted_lines": max(last - shown, 0),
        "estimated_tokens": len(prompt) // _CHARACTERS_PER_TOKEN,
        "includes_source": bool(code),
    }
    return Context(prompt, outline, ranges)


def _facts(finding: Finding) -> dict[str, Any]:
    names = ("rule_id", "title", "severity", "origin", "path", "start_line", "end_line", "message",
             "recommendation")  # fmt: skip
    return {name: getattr(finding, name) for name in names}


def _metrics(analysis: Analysis, path: str) -> dict[str, Any] | None:
    found = next((f for f in analysis.files if f["path"] == path), None)
    if found is None:
        return None
    functions = sorted(found["functions"], key=lambda f: -f["cognitive"])[:15]
    return {k: found[k] for k in ("language", "loc", "maintainability")} | {"functions": functions}
