"""Carry finding status across analyses, and record every change."""

from __future__ import annotations

import uuid
from collections import Counter
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import Analysis, AnalysisFinding, Finding, FindingEvent, SourceFile, User, now

STATUSES = ("open", "in_progress", "resolved", "ignored", "false_positive")
NEEDS_REASON = {"ignored", "false_positive"}
SUPPRESSED = ("ignored", "false_positive")
_COPIED = (
    "rule_id", "title", "category", "severity", "origin", "source", "path", "start_line",
    "end_line", "symbol", "message", "recommendation", "evidence", "confidence", "data",
)  # fmt: skip


def suppressed_fingerprints(db: Session, repository_id: uuid.UUID) -> set[str]:
    query = select(Finding.fingerprint).where(
        Finding.repository_id == repository_id, Finding.status.in_(SUPPRESSED)
    )
    return set(db.scalars(query))


def record(db: Session, analysis: Analysis, result: dict[str, Any]) -> None:
    """Store one analysis: update known findings, add new ones, resolve what is gone."""
    repository_id = analysis.repository_id
    known = {
        f.fingerprint: f
        for f in db.scalars(select(Finding).where(Finding.repository_id == repository_id))
    }
    seen: set[str] = set()
    for item in result["findings"]:
        seen.add(item["fingerprint"])
        finding = known.get(item["fingerprint"])
        if finding is None:
            finding = _create(db, repository_id, item)
        else:
            _refresh(db, finding, item)
        db.add(
            AnalysisFinding(
                analysis_id=analysis.id, finding_id=finding.id, severity=finding.severity,
                path=finding.path, start_line=finding.start_line, end_line=finding.end_line,
                message=finding.message,
            )
        )  # fmt: skip
    ran = {"sentinel"} | {t["tool"] for t in result["tools"] if t["status"] == "completed"}
    for fingerprint, finding in known.items():
        gone = fingerprint not in seen and finding.status in ("open", "in_progress")
        if gone and finding.origin != "ai" and finding.source in ran:
            _move(db, finding, "resolved", None, "resolved", "No longer found by the analysis.")
    active = [i for i in result["findings"] if _is_active(known.get(i["fingerprint"]))]
    analysis.counts = {
        "total": len(active),
        "suppressed": len(result["findings"]) - len(active),
        "new": sum(1 for i in result["findings"] if i["fingerprint"] not in known),
        "severity": dict(Counter(i["severity"] for i in active)),
        "category": dict(Counter(i["category"] for i in active)),
        "origin": dict(Counter(i["origin"] for i in active)),
    }
    _store_sources(db, repository_id, result.get("sources", {}))


def _is_active(finding: Finding | None) -> bool:
    return finding is None or finding.status not in SUPPRESSED


def _create(db: Session, repository_id: uuid.UUID, item: dict[str, Any]) -> Finding:
    finding = Finding(
        id=uuid.uuid4(), repository_id=repository_id, fingerprint=item["fingerprint"],
        references=list(item["references"]), **{name: item[name] for name in _COPIED},
    )  # fmt: skip
    db.add(finding)
    db.flush()
    db.add(FindingEvent(finding_id=finding.id, kind="created", to_status="open"))
    return finding


def _refresh(db: Session, finding: Finding, item: dict[str, Any]) -> None:
    for name in _COPIED:
        setattr(finding, name, item[name])
    finding.references = list(item["references"])
    finding.last_seen_at = now()
    if finding.status == "resolved":
        _move(db, finding, "open", None, "reopened", "Found again by the analysis.")


def _store_sources(db: Session, repository_id: uuid.UUID, sources: dict[str, str]) -> None:
    db.execute(delete(SourceFile).where(SourceFile.repository_id == repository_id))
    db.add_all(
        SourceFile(repository_id=repository_id, path=p, content=c) for p, c in sources.items()
    )


def change_status(db: Session, finding: Finding, status: str, user: User, note: str) -> None:
    _move(db, finding, status, user.id, "status", note)


def _move(
    db: Session, finding: Finding, status: str, actor: uuid.UUID | None, kind: str, note: str
) -> None:
    db.add(
        FindingEvent(
            finding_id=finding.id, actor_id=actor, kind=kind, from_status=finding.status,
            to_status=status, note=note,
        )
    )  # fmt: skip
    finding.status = status


def suppress_rule(
    db: Session, repository_id: uuid.UUID, rule_id: str, user: User, why: str
) -> None:
    for finding in _of_rule(db, repository_id, rule_id, ("open", "in_progress")):
        _move(db, finding, "ignored", user.id, "rule_disabled", why)


def restore_rule(db: Session, repository_id: uuid.UUID, rule_id: str, user: User) -> None:
    """Reopen only what disabling the rule had closed, not what a person ignored."""
    for finding in _of_rule(db, repository_id, rule_id, ("ignored",)):
        latest = db.scalar(
            select(FindingEvent)
            .where(FindingEvent.finding_id == finding.id)
            .order_by(FindingEvent.created_at.desc())
            .limit(1)
        )
        if latest and latest.kind == "rule_disabled":
            _move(db, finding, "open", user.id, "rule_enabled", "The rule was enabled again.")


def _of_rule(
    db: Session, repository_id: uuid.UUID, rule_id: str, statuses: tuple[str, ...]
) -> list[Finding]:
    query = select(Finding).where(
        Finding.repository_id == repository_id,
        Finding.rule_id == rule_id,
        Finding.status.in_(statuses),
    )
    return list(db.scalars(query))
