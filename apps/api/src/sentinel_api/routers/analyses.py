from __future__ import annotations

import re
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Response

from ..deps import Db, OwnAnalysis, limit_by_user
from ..models import Analysis
from ..reports import RENDERERS, collect
from ..schemas import analysis_out
from ..services.analysis import ACTIVE
from ..worker import run_analysis
from .repositories import _refuse_if_active

router = APIRouter(prefix="/analyses/{analysis_id}", tags=["analyses"])


@router.get("")
def get_analysis(analysis: OwnAnalysis) -> dict[str, Any]:
    return analysis_out(analysis)


@router.get("/files")
def files(analysis: OwnAnalysis) -> list[Any]:
    return _completed(analysis).files


@router.get("/graph")
def graph(analysis: OwnAnalysis) -> dict[str, Any]:
    return _completed(analysis).graph


@router.get("/architecture")
def architecture(analysis: OwnAnalysis) -> dict[str, Any]:
    return _completed(analysis).architecture


@router.get("/inventory")
def inventory(analysis: OwnAnalysis) -> dict[str, Any]:
    return _completed(analysis).inventory


@router.post("/cancel")
def cancel(analysis: OwnAnalysis, db: Db) -> dict[str, Any]:
    if analysis.status not in ACTIVE:
        raise HTTPException(409, "This analysis has already finished.")
    analysis.cancel_requested = True
    if analysis.status == "queued":
        analysis.status = "cancelled"
    db.commit()
    return analysis_out(analysis)


@router.post("/retry", dependencies=[limit_by_user("analysis", 30, 3600)])
def retry(analysis: OwnAnalysis, db: Db) -> dict[str, Any]:
    if analysis.status not in ("failed", "cancelled"):
        raise HTTPException(409, "Only failed or cancelled analyses can run again.")
    _refuse_if_active(db, analysis.repository)
    analysis.status, analysis.stage, analysis.progress = "queued", "queued", 0
    analysis.error, analysis.finished_at = None, None
    analysis.cancel_requested, analysis.attempts = False, 0
    db.commit()
    run_analysis.send(str(analysis.id))
    return analysis_out(analysis)


@router.get("/report", dependencies=[limit_by_user("report", 60, 3600)])
def report(
    analysis: OwnAnalysis, db: Db, format: Literal["pdf", "html", "json", "md"] = "pdf"
) -> Response:
    render, media_type = RENDERERS[format]
    content = render(collect(db, _completed(analysis)))
    slug = re.sub(r"[^a-z0-9]+", "-", analysis.repository.name.lower()).strip("-") or "repository"
    name = f"sentinel-{slug}-{analysis.created_at:%Y-%m-%d}.{format}"
    headers = {
        "Content-Disposition": f'attachment; filename="{name}"',
        "Content-Security-Policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'",
    }
    return Response(content, media_type=media_type, headers=headers)


def _completed(analysis: Analysis) -> Analysis:
    if analysis.status != "completed":
        raise HTTPException(409, "This analysis has no results yet.")
    return analysis
