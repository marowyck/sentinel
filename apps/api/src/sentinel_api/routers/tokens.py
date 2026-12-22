from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from ..crypto import hash_token, new_token
from ..deps import CurrentUser, Db
from ..models import ApiToken
from ..schemas import TokenCreate

router = APIRouter(prefix="/tokens", tags=["tokens"])
_MAX_TOKENS = 20
_PREFIX_LENGTH = 10


@router.get("")
def list_tokens(user: CurrentUser, db: Db) -> list[dict[str, Any]]:
    query = select(ApiToken).where(ApiToken.user_id == user.id).order_by(ApiToken.created_at)
    return [_out(token) for token in db.scalars(query)]


@router.post("", status_code=201)
def create_token(body: TokenCreate, user: CurrentUser, db: Db) -> dict[str, Any]:
    """The full value is returned once and only its hash is stored."""
    count = db.scalar(select(func.count()).where(ApiToken.user_id == user.id)) or 0
    if count >= _MAX_TOKENS:
        raise HTTPException(400, f"You can have up to {_MAX_TOKENS} tokens. Delete one first.")
    value = new_token("snt_")
    token = ApiToken(
        user_id=user.id, name=body.name, prefix=value[:_PREFIX_LENGTH], token_hash=hash_token(value)
    )
    db.add(token)
    db.commit()
    return _out(token) | {"token": value}


@router.delete("/{token_id}", status_code=204)
def delete_token(token_id: uuid.UUID, user: CurrentUser, db: Db) -> None:
    token = db.get(ApiToken, token_id)
    if token is None or token.user_id != user.id:
        raise HTTPException(404, "Token not found.")
    db.delete(token)
    db.commit()


def _out(token: ApiToken) -> dict[str, Any]:
    names = ("id", "name", "prefix", "created_at", "last_used_at")
    return {name: getattr(token, name) for name in names}
