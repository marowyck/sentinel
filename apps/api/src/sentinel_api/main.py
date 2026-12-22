from __future__ import annotations

from fastapi import APIRouter, FastAPI
from sqlalchemy import text

from . import __doc__ as description
from . import logs
from .deps import Db, get_redis
from .middleware import BodyLimit, SecurityHeaders
from .routers import (
    analyses,
    auth,
    findings,
    github,
    overview,
    repositories,
    reviews,
    rules,
    tokens,
)
from .settings import get_settings

logs.configure()
app = FastAPI(
    title="Sentinel API",
    version="1",
    description=description or "",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)
app.add_middleware(BodyLimit, upload_limit=get_settings().max_upload_bytes)
app.add_middleware(SecurityHeaders)
app.add_middleware(logs.RequestLog)

v1 = APIRouter(prefix="/api/v1")
for module in (auth, github, tokens, overview, repositories, analyses, findings, rules, reviews):
    v1.include_router(module.router)
app.include_router(v1)


@app.get("/api/health", tags=["health"])
def health(db: Db) -> dict[str, str]:
    db.execute(text("select 1"))
    get_redis().ping()
    return {"status": "ok"}
