from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from sqlalchemy import select

from ..deps import CurrentUser, Db
from ..models import Analysis, Repository
from ..schemas import analysis_out, repository_out
from .repositories import latest_completed

router = APIRouter(prefix="/overview", tags=["overview"])
_RECENT = 12


@router.get("")
def overview(user: CurrentUser, db: Db) -> dict[str, Any]:
    """Everything the first page needs, from stored analyses only."""
    repositories = list(db.scalars(select(Repository).where(Repository.owner_id == user.id)))
    names = {r.id: r.name for r in repositories}
    latest = latest_completed(db, list(names))
    recent = db.scalars(
        select(Analysis)
        .where(Analysis.repository_id.in_(names))
        .order_by(Analysis.created_at.desc())
        .limit(_RECENT)
    )
    return {
        "repositories": [repository_out(r, latest.get(r.id)) for r in repositories],
        "recent": [analysis_out(a) | {"repository_name": names[a.repository_id]} for a in recent],
    }
