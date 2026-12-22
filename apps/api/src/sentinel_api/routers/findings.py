from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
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
_MAX_GROUPS = 200


class Filters(BaseModel):
    repository_id: uuid.UUID | None = None
    severity: list[SeverityName] = []
    status: list[Status] = []
    category: list[str] = Field([], max_length=20)
    origin: list[str] = Field([], max_length=20)
    rule: str | None = None
    path: str | None = None
    q: str | None = Field(None, max_length=200)


class Listing(Filters):
    sort: Literal["severity", "path", "rule", "created"] = "severity"
    group: Literal["rule", "file", "category", "severity"] | None = None
    page: int = Field(1, ge=1, le=10_000)
    size: int = Field(50, ge=1, le=100)


def _filtered(query: Select, user_id: uuid.UUID, filters: Filters) -> Select:
    query = query.join(Repository, Finding.repository_id == Repository.id)
    query = query.where(Repository.owner_id == user_id)
    for name in ("repository_id", "rule", "path"):
        if value := getattr(filters, name):
            query = query.where(getattr(Finding, "rule_id" if name == "rule" else name) == value)
    for name in ("severity", "status", "category", "origin"):
        if values := getattr(filters, name):
            query = query.where(getattr(Finding, name).in_(values))
    if filters.q:
        columns = (Finding.title, Finding.message, Finding.path, Finding.rule_id, Finding.symbol)
        matches = (c.icontains(filters.q, autoescape=True) for c in columns)
        query = query.where(or_(*matches))
    return query


@router.get("")
def list_findings(
    user: CurrentUser, db: Db, options: Annotated[Listing, Query()]
) -> dict[str, Any]:
    severities = select(Finding.severity, func.count())
    counts = _filtered(severities, user.id, options).group_by(Finding.severity)
    by_severity: dict[str, int] = dict(db.execute(counts).tuples().all())
    query = _filtered(select(Finding), user.id, options).options(joinedload(Finding.repository))
    query = query.order_by(*_SORTS[options.sort], Finding.id)
    query = query.offset((options.page - 1) * options.size).limit(options.size)
    return {
        "items": [finding_out(finding) for finding in db.scalars(query)],
        "total": sum(by_severity.values()),
        "severity": by_severity,
        "groups": _groups(db, user.id, options),
        "page": options.page,
        "size": options.size,
    }


def _groups(db: Db, user_id: uuid.UUID, options: Listing) -> list[dict[str, Any]]:
    if options.group is None:
        return []
    column = _GROUPS[options.group]
    query = select(column, func.max(Finding.title), func.count(), func.min(_RANK))
    query = _filtered(query, user_id, options).group_by(column)
    rows = db.execute(query.order_by(func.min(_RANK), func.count().desc()).limit(_MAX_GROUPS))
    return [
        {
            "key": key,
            "label": title if options.group == "rule" else key,
            "count": count,
            "worst": SEVERITIES[rank],
        }
        for key, title, count, rank in rows
    ]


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
