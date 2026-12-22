from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.orm import joinedload

from ..deps import CurrentUser, Db, OwnFinding
from ..models import Finding, FindingEvent, Repository, SourceFile
from ..schemas import BulkStatusChange, SeverityName, Status, StatusChange, finding_out
from ..services.findings import NEEDS_REASON, change_status

router = APIRouter(prefix="/findings", tags=["findings"])
SEVERITIES = ("critical", "high", "medium", "low", "info")
_RANK = case({name: index for index, name in enumerate(SEVERITIES)}, value=Finding.severity)
_SORTS = {
    "severity": (_RANK, Finding.path, Finding.start_line),
    "path": (Finding.path, Finding.start_line),
    "rule": (Finding.rule_id, _RANK, Finding.path),
    "created": (Finding.created_at.desc(), _RANK, Finding.path),
}
_GROUPS = {"rule": Finding.rule_id, "file": Finding.path, "category": Finding.category,
           "severity": Finding.severity}  # fmt: skip
_CONTEXT_LINES = 8
_MAX_LINES = 120
Many = Annotated[list[str] | None, Query(max_length=20)]


def _filtered(
    query: Select, user_id: uuid.UUID, repository_id: uuid.UUID | None, severity: list | None,
    status: list | None, category: Many, origin: Many, rule: str | None, path: str | None,
    q: str | None,
) -> Select:  # fmt: skip
    query = query.join(Repository, Finding.repository_id == Repository.id)
    query = query.where(Repository.owner_id == user_id)
    if repository_id:
        query = query.where(Finding.repository_id == repository_id)
    if rule:
        query = query.where(Finding.rule_id == rule)
    if path:
        query = query.where(Finding.path == path)
    pairs = ((Finding.severity, severity), (Finding.status, status),
             (Finding.category, category), (Finding.origin, origin))  # fmt: skip
    for column, values in pairs:
        if values:
            query = query.where(column.in_(values))
    if q:
        columns = (Finding.title, Finding.message, Finding.path, Finding.rule_id, Finding.symbol)
        query = query.where(or_(*(c.icontains(q, autoescape=True) for c in columns)))
    return query


@router.get("")
def list_findings(
    user: CurrentUser,
    db: Db,
    repository_id: uuid.UUID | None = None,
    severity: Annotated[list[SeverityName] | None, Query()] = None,
    status: Annotated[list[Status] | None, Query()] = None,
    category: Many = None,
    origin: Many = None,
    rule: str | None = None,
    path: str | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    sort: Literal["severity", "path", "rule", "created"] = "severity",
    group: Literal["rule", "file", "category", "severity"] | None = None,
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> dict[str, Any]:
    filters = (user.id, repository_id, severity, status, category, origin, rule, path, q)
    counts = _filtered(select(Finding.severity, func.count()), *filters).group_by(Finding.severity)
    by_severity: dict[str, int] = dict(db.execute(counts).tuples().all())
    groups = []
    if group:
        column = _GROUPS[group]
        grouped = _filtered(
            select(column, func.max(Finding.title), func.count(), func.min(_RANK)), *filters
        )
        rows = db.execute(
            grouped.group_by(column).order_by(func.min(_RANK), func.count().desc()).limit(200)
        )
        groups = [
            {"key": key, "label": title if group == "rule" else key, "count": count,
             "worst": SEVERITIES[rank]}
            for key, title, count, rank in rows
        ]  # fmt: skip
    query = _filtered(select(Finding), *filters).options(joinedload(Finding.repository))
    query = query.order_by(*_SORTS[sort], Finding.id).offset((page - 1) * size).limit(size)
    return {
        "items": [finding_out(finding) for finding in db.scalars(query)],
        "total": sum(by_severity.values()),
        "severity": by_severity,
        "groups": groups,
        "page": page,
        "size": size,
    }


@router.get("/{finding_id}")
def get_finding(finding: OwnFinding, db: Db) -> dict[str, Any]:
    events = db.scalars(
        select(FindingEvent)
        .where(FindingEvent.finding_id == finding.id)
        .order_by(FindingEvent.created_at.desc())
        .options(joinedload(FindingEvent.actor))
    )
    return finding_out(finding) | {
        "source_code": _source(db, finding),
        "events": [
            {
                "id": e.id, "kind": e.kind, "from": e.from_status, "to": e.to_status,
                "note": e.note, "created_at": e.created_at,
                "actor": e.actor.name if e.actor else None,
            }
            for e in events
        ],
    }  # fmt: skip


def _source(db: Db, finding: Finding) -> dict[str, Any] | None:
    stored = db.get(SourceFile, (finding.repository_id, finding.path))
    if stored is None:
        return None
    lines = stored.content.splitlines()
    first = max(finding.start_line - _CONTEXT_LINES, 1)
    last = min(finding.end_line + _CONTEXT_LINES, first + _MAX_LINES, len(lines))
    return {"start": first, "lines": lines[first - 1 : last], "truncated": last < finding.end_line}


@router.patch("/{finding_id}")
def update_finding(
    body: StatusChange, finding: OwnFinding, user: CurrentUser, db: Db
) -> dict[str, Any]:
    _check(body)
    change_status(db, finding, body.status, user, body.note.strip())
    db.commit()
    return get_finding(finding, db)


@router.post("/bulk")
def update_many(body: BulkStatusChange, user: CurrentUser, db: Db) -> dict[str, int]:
    _check(body)
    try:
        ids = [uuid.UUID(value) for value in body.ids]
    except ValueError as error:
        raise HTTPException(422, "One of the ids is not valid.") from error
    query = select(Finding).join(Repository).where(
        Finding.id.in_(ids), Repository.owner_id == user.id, Finding.status != body.status
    )  # fmt: skip
    changed = list(db.scalars(query))
    for finding in changed:
        change_status(db, finding, body.status, user, body.note.strip())
    db.commit()
    return {"changed": len(changed)}


def _check(body: StatusChange) -> None:
    if body.status in NEEDS_REASON and len(body.note.strip()) < 3:
        raise HTTPException(422, "Write a short reason, so others know why this was dismissed.")
