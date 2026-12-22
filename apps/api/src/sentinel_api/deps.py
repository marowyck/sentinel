"""Request dependencies: identity, CSRF, ownership and rate limits."""

from __future__ import annotations

import secrets
import uuid
from collections.abc import Callable
from functools import lru_cache
from typing import Annotated

import redis
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .crypto import hash_token
from .db import get_db
from .models import Analysis, ApiToken, Finding, LoginSession, Repository, User, now
from .settings import get_settings

COOKIE = "sentinel_session"
Db = Annotated[Session, Depends(get_db)]
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def current_session(request: Request, db: Db) -> LoginSession:
    token = request.cookies.get(COOKIE)
    session = None
    if token:
        query = select(LoginSession).where(LoginSession.token_hash == hash_token(token))
        session = db.scalar(query)
    if session is None or session.expires_at < now():
        raise HTTPException(401, "Sign in to continue.")
    if request.method not in _SAFE_METHODS:
        sent = request.headers.get("x-csrf-token", "")
        if not secrets.compare_digest(sent.encode(), session.csrf_token.encode()):
            raise HTTPException(403, "This page is out of date. Reload it and try again.")
    return session


CurrentSession = Annotated[LoginSession, Depends(current_session)]


def current_user(session: CurrentSession) -> User:
    return session.user


def token_or_session_user(request: Request, db: Db) -> User:
    """Only the endpoints used by the CLI accept API tokens."""
    scheme, _, value = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer":
        return current_session(request, db).user
    token = db.scalar(select(ApiToken).where(ApiToken.token_hash == hash_token(value)))
    if token is None:
        raise HTTPException(401, "This API token is not valid.")
    token.last_used_at = now()
    db.commit()
    return token.user


CurrentUser = Annotated[User, Depends(current_user)]
CliUser = Annotated[User, Depends(token_or_session_user)]


def owned_repository(db: Session, user: User, repository_id: uuid.UUID) -> Repository:
    """404 for other people's repositories, so their existence is not revealed."""
    repository = db.get(Repository, repository_id)
    if repository is None or repository.owner_id != user.id:
        raise HTTPException(404, "Repository not found.")
    return repository


def _repository(repository_id: uuid.UUID, db: Db, user: CurrentUser) -> Repository:
    return owned_repository(db, user, repository_id)


def _analysis(analysis_id: uuid.UUID, db: Db, user: CliUser) -> Analysis:
    analysis = db.get(Analysis, analysis_id)
    if analysis is None or analysis.repository.owner_id != user.id:
        raise HTTPException(404, "Analysis not found.")
    return analysis


def _finding(finding_id: uuid.UUID, db: Db, user: CurrentUser) -> Finding:
    finding = db.get(Finding, finding_id)
    if finding is None or finding.repository.owner_id != user.id:
        raise HTTPException(404, "Finding not found.")
    return finding


OwnRepository = Annotated[Repository, Depends(_repository)]
OwnAnalysis = Annotated[Analysis, Depends(_analysis)]
OwnFinding = Annotated[Finding, Depends(_finding)]


@lru_cache
def get_redis() -> redis.Redis:
    return redis.Redis.from_url(get_settings().redis_url)


def client_address(request: Request) -> str:
    """Entries on the left can be invented by the visitor, so count from the right.

    The web container adds the last one, and each reverse proxy in front adds one more.
    """
    forwarded = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",")]
    position = get_settings().proxies_in_front + 1
    if forwarded[0] and len(forwarded) >= position:
        return forwarded[-position]
    return request.client.host if request.client else "unknown"


def hit(name: str, key: str, limit: int, seconds: int) -> None:
    """Count one use, and refuse when the window is full."""
    client = get_redis()
    bucket = f"rate:{name}:{hash_token(key)[:32]}"
    pipeline = client.pipeline()
    pipeline.incr(bucket)
    pipeline.expire(bucket, seconds, nx=True)
    pipeline.ttl(bucket)
    count, _, remaining = pipeline.execute()
    if count > limit:
        raise HTTPException(
            429, "Too many requests. Wait a moment and try again.", {"Retry-After": str(remaining)}
        )


def limit_by_address(name: str, limit: int, seconds: int) -> Callable:
    def check(request: Request) -> None:
        hit(name, client_address(request), limit, seconds)

    return Depends(check)


def limit_by_user(name: str, limit: int, seconds: int) -> Callable:
    def check(user: CliUser) -> None:
        hit(name, str(user.id), limit, seconds)

    return Depends(check)
