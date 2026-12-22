"""Optional AI review. Nothing is sent until the user asks for it."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from ..ai.context import ContextError, build
from ..ai.providers import available
from ..ai.service import promote
from ..crypto import encrypt
from ..deps import CurrentUser, Db, OwnRepository, limit_by_user
from ..models import AiReview, Repository
from ..schemas import AiSettings, ReviewRequest, finding_out
from ..worker import run_review

router = APIRouter(tags=["ai"])
_HISTORY = 50


@router.get("/ai/settings")
def get_settings(user: CurrentUser) -> dict[str, Any]:
    return {
        "provider": user.ai_provider, "model": user.ai_model, "has_key": user.ai_key is not None,
        "providers": available(),
    }  # fmt: skip


@router.put("/ai/settings")
def save_settings(body: AiSettings, user: CurrentUser, db: Db) -> dict[str, Any]:
    if body.provider not in {p["id"] for p in available()}:
        raise HTTPException(400, "This provider is not available on this server.")
    if body.key:
        user.ai_key = encrypt(body.key)
    elif user.ai_provider != body.provider or not user.ai_key:
        raise HTTPException(422, "Enter an API key for this provider.")
    user.ai_provider, user.ai_model = body.provider, body.model
    db.commit()
    return get_settings(user)


@router.delete("/ai/settings", status_code=204)
def delete_settings(user: CurrentUser, db: Db) -> None:
    user.ai_provider = user.ai_model = user.ai_key = None
    db.commit()


@router.post("/repositories/{repository_id}/reviews/preview")
def preview(body: ReviewRequest, repository: OwnRepository, db: Db) -> dict[str, Any]:
    """What would leave this server, before anything does."""
    return _context(db, repository, body).outline


@router.get("/repositories/{repository_id}/reviews")
def list_reviews(repository: OwnRepository, db: Db) -> list[dict[str, Any]]:
    query = (
        select(AiReview)
        .where(AiReview.repository_id == repository.id)
        .order_by(AiReview.created_at.desc())
        .limit(_HISTORY)
    )
    return [_out(review) for review in db.scalars(query)]


@router.post(
    "/repositories/{repository_id}/reviews",
    status_code=201,
    dependencies=[limit_by_user("review", 40, 3600)],
)
def create_review(
    body: ReviewRequest, repository: OwnRepository, user: CurrentUser, db: Db
) -> dict[str, Any]:
    if not (user.ai_provider and user.ai_model and user.ai_key):
        raise HTTPException(400, "Choose an AI provider in Settings first.")
    context = _context(db, repository, body)
    review = AiReview(
        repository_id=repository.id, kind=body.kind, finding_id=_uuid(body.finding_id),
        path=body.path, provider=user.ai_provider, model=user.ai_model, context=context.outline,
    )  # fmt: skip
    db.add(review)
    db.commit()
    run_review.send(str(review.id))
    return _out(review)


@router.get("/reviews/{review_id}")
def get_review(review_id: uuid.UUID, user: CurrentUser, db: Db) -> dict[str, Any]:
    return _out(_owned(db, user, review_id))


@router.post("/reviews/{review_id}/suggestions/{index}/finding", status_code=201)
def add_to_findings(review_id: uuid.UUID, index: int, user: CurrentUser, db: Db) -> dict[str, Any]:
    review = _owned(db, user, review_id)
    suggestions = review.result.get("suggestions", [])
    if not 0 <= index < len(suggestions):
        raise HTTPException(404, "Suggestion not found.")
    return finding_out(promote(db, review, index, user))


def _context(db: Db, repository: Repository, body: ReviewRequest):
    try:
        return build(db, repository, body.kind, _uuid(body.finding_id), body.path)
    except ContextError as error:
        raise HTTPException(422, str(error)) from error


def _uuid(value: str | None) -> uuid.UUID | None:
    try:
        return uuid.UUID(value) if value else None
    except ValueError as error:
        raise HTTPException(422, "The finding id is not valid.") from error


def _owned(db: Db, user: CurrentUser, review_id: uuid.UUID) -> AiReview:
    review = db.get(AiReview, review_id)
    if review is None or db.get_one(Repository, review.repository_id).owner_id != user.id:
        raise HTTPException(404, "Review not found.")
    return review


def _out(review: AiReview) -> dict[str, Any]:
    names = (
        "id", "repository_id", "finding_id", "kind", "path", "status", "error", "provider",
        "model", "result", "context", "input_tokens", "output_tokens", "cost_usd", "created_at",
        "finished_at",
    )  # fmt: skip
    return {name: getattr(review, name) for name in names}
