"""GitHub sign-in, and a separate explicit grant for private repositories."""

from __future__ import annotations

import secrets
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..crypto import encrypt, hash_token, new_token
from ..deps import COOKIE, CurrentUser, Db, get_redis, limit_by_address
from ..models import LoginSession, User, now
from ..settings import get_settings
from .auth import start_session

router = APIRouter(prefix="/auth/github", tags=["auth"])
_STATE_COOKIE = "sentinel_oauth"
_STATE_SECONDS = 600
_TIMEOUT = 15
_SCOPES = {"login": "read:user user:email", "private": "read:user user:email repo"}


@router.get("/start", dependencies=[limit_by_address("github", 20, 900)])
def start(purpose: str = "login") -> RedirectResponse:
    settings = get_settings()
    if not settings.github_enabled:
        raise HTTPException(404, "GitHub is not configured on this server.")
    if purpose not in _SCOPES:
        raise HTTPException(400, "Unknown purpose.")
    state = new_token()
    get_redis().set(f"oauth:{hash_token(state)}", purpose, ex=_STATE_SECONDS)
    query = urlencode(
        {
            "client_id": settings.github_client_id,
            "redirect_uri": f"{settings.public_url}/api/v1/auth/github/callback",
            "scope": _SCOPES[purpose],
            "state": state,
        }
    )
    response = RedirectResponse(f"https://github.com/login/oauth/authorize?{query}", 303)
    response.set_cookie(
        _STATE_COOKIE, state, max_age=_STATE_SECONDS, httponly=True, samesite="lax",
        secure=settings.secure_cookies, path="/api/v1/auth/github",
    )  # fmt: skip
    return response


@router.get("/callback")
def callback(request: Request, db: Db, code: str = "", state: str = "") -> RedirectResponse:
    expected = request.cookies.get(_STATE_COOKIE, "")
    purpose = get_redis().getdel(f"oauth:{hash_token(state)}") if state else None
    if not code or purpose is None or not secrets.compare_digest(state.encode(), expected.encode()):
        return _back("/login?error=github_state")
    try:
        token, scopes = exchange(code)
        profile = fetch_profile(token)
    except (httpx.HTTPError, KeyError, ValueError):
        return _back("/login?error=github_unavailable")
    signed_in = _signed_in_user(request, db)
    if signed_in:
        return _connect(db, signed_in, profile, token if "repo" in scopes else None)
    return _sign_in(db, profile)


@router.delete("", status_code=204)
def disconnect(user: CurrentUser, db: Db) -> None:
    if user.password_hash is None:
        raise HTTPException(400, "Set a password first, or you will not be able to sign in again.")
    user.github_id = user.github_login = user.github_token = None
    db.commit()


def exchange(code: str) -> tuple[str, set[str]]:
    settings = get_settings()
    reply = httpx.post(
        "https://github.com/login/oauth/access_token",
        data={
            "client_id": settings.github_client_id,
            "client_secret": settings.github_client_secret.get_secret_value(),
            "code": code,
        },
        headers={"Accept": "application/json"}, timeout=_TIMEOUT,
    )  # fmt: skip
    reply.raise_for_status()
    data = reply.json()
    return data["access_token"], set(data.get("scope", "").split(","))


def fetch_profile(token: str) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    with httpx.Client(
        base_url="https://api.github.com", headers=headers, timeout=_TIMEOUT
    ) as client:
        profile = client.get("/user").raise_for_status().json()
        emails = client.get("/user/emails").raise_for_status().json()
    email = next((e["email"] for e in emails if e["primary"] and e["verified"]), None)
    login = profile["login"]
    return {
        "id": profile["id"],
        "login": login,
        "name": profile.get("name") or login,
        "email": email,
    }


def _signed_in_user(request: Request, db: Session) -> User | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    session = db.scalar(select(LoginSession).where(LoginSession.token_hash == hash_token(token)))
    return session.user if session and session.expires_at > now() else None


def _connect(db: Session, user: User, profile: dict, token: str | None) -> RedirectResponse:
    owner = db.scalar(select(User).where(User.github_id == profile["id"]))
    if owner and owner.id != user.id:
        return _back("/settings?error=github_taken")
    user.github_id, user.github_login = profile["id"], profile["login"]
    if token:
        user.github_token = encrypt(token)
    db.commit()
    return _back("/settings?github=connected")


def _sign_in(db: Session, profile: dict) -> RedirectResponse:
    user = db.scalar(select(User).where(User.github_id == profile["id"]))
    if user is None:
        if not profile["email"]:
            return _back("/login?error=github_email")
        if db.scalar(select(User).where(User.email == profile["email"].lower())):
            # Linking on a matching email alone would let one account take over another.
            return _back("/login?error=github_link")
        if not get_settings().allow_registration:
            return _back("/login?error=registration_closed")
        user = User(
            email=profile["email"].lower(), name=profile["name"][:100], github_id=profile["id"],
            github_login=profile["login"],
        )  # fmt: skip
        db.add(user)
        db.commit()
    response = _back("/overview")
    start_session(db, user, response)
    return response


def _back(path: str) -> RedirectResponse:
    response = RedirectResponse(f"{get_settings().public_url}{path}", 303)
    response.delete_cookie(_STATE_COOKIE, path="/api/v1/auth/github")
    return response
