from __future__ import annotations

import uuid
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import CliUser, CurrentUser, Db, OwnRepository, limit_by_user, owned_repository
from ..models import Analysis, Repository
from ..schemas import RepositoryCreate, RepositoryUpdate, analysis_out, repository_out
from ..services.analysis import ACTIVE, discard_uploads, fail_stale, uploads_dir
from ..services.ingest import BRANCH, IngestError, parse_github_url
from ..worker import run_analysis

router = APIRouter(prefix="/repositories", tags=["repositories"])
_CHUNK = 1024 * 1024
_HISTORY = 100
analysis_limit = limit_by_user("analysis", 30, 3600)


@router.get("")
def list_repositories(user: CurrentUser, db: Db) -> list[dict[str, Any]]:
    query = select(Repository).where(Repository.owner_id == user.id).order_by(Repository.name)
    repositories = list(db.scalars(query))
    latest = latest_completed(db, [r.id for r in repositories])
    active = _active(db, [r.id for r in repositories])
    return [repository_out(r, latest.get(r.id), active.get(r.id)) for r in repositories]


@router.post("", status_code=201, dependencies=[analysis_limit])
def add_from_github(body: RepositoryCreate, user: CurrentUser, db: Db) -> dict[str, Any]:
    try:
        owner, name = parse_github_url(body.url)
    except IngestError as error:
        raise HTTPException(422, str(error)) from error
    if body.private and not user.github_token:
        raise HTTPException(400, "Connect GitHub in Settings before adding a private repository.")
    repository = Repository(
        owner_id=user.id, name=f"{owner}/{name}", source="github",
        url=f"https://github.com/{owner}/{name}", branch=_branch(body.branch), private=body.private,
    )  # fmt: skip
    db.add(repository)
    db.flush()
    return repository_out(repository, active=enqueue(db, repository))


@router.post("/upload", status_code=201, dependencies=[analysis_limit])
def add_from_archive(
    file: Annotated[UploadFile, File()],
    name: Annotated[str, Form(min_length=1, max_length=100)],
    user: CurrentUser,
    db: Db,
) -> dict[str, Any]:
    archive = _save(file)
    repository = Repository(owner_id=user.id, name=name.strip() or "Untitled", source="upload")
    db.add(repository)
    db.flush()
    return repository_out(repository, active=enqueue(db, repository, archive))


@router.post("/{repository_id}/upload", status_code=201, dependencies=[analysis_limit])
def upload_new_version(
    repository_id: uuid.UUID, file: Annotated[UploadFile, File()], user: CliUser, db: Db
) -> dict[str, Any]:
    """Also used by `sentinel push`, so it accepts API tokens."""
    repository = owned_repository(db, user, repository_id)
    if repository.source != "upload":
        raise HTTPException(400, "This repository is read from GitHub. Start an analysis instead.")
    _refuse_if_active(db, repository)
    return analysis_out(enqueue(db, repository, _save(file)))


@router.get("/{repository_id}")
def get_repository(repository: OwnRepository, db: Db) -> dict[str, Any]:
    fail_stale(db, repository.id)
    latest, active = latest_completed(db, [repository.id]), _active(db, [repository.id])
    return repository_out(repository, latest.get(repository.id), active.get(repository.id))


@router.patch("/{repository_id}")
def update_repository(body: RepositoryUpdate, repository: OwnRepository, db: Db) -> dict[str, Any]:
    changes = body.model_dump(exclude_unset=True)
    if "branch" in changes:
        changes["branch"] = _branch(changes["branch"])
    for name, value in changes.items():
        if value is not None or name == "branch":
            setattr(repository, name, value)
    db.commit()
    return get_repository(repository, db)


@router.delete("/{repository_id}", status_code=204)
def delete_repository(repository: OwnRepository, db: Db) -> None:
    query = select(Analysis.archive).where(Analysis.repository_id == repository.id)
    archives = [name for name in db.scalars(query) if name]
    db.delete(repository)
    db.commit()
    discard_uploads(archives)


@router.get("/{repository_id}/analyses")
def list_analyses(repository: OwnRepository, db: Db) -> list[dict[str, Any]]:
    fail_stale(db, repository.id)
    query = (
        select(Analysis)
        .where(Analysis.repository_id == repository.id)
        .order_by(Analysis.created_at.desc())
        .limit(_HISTORY)
    )
    return [analysis_out(analysis) for analysis in db.scalars(query)]


@router.post("/{repository_id}/analyses", status_code=201, dependencies=[analysis_limit])
def start_analysis(repository: OwnRepository, db: Db) -> dict[str, Any]:
    if repository.source != "github":
        raise HTTPException(400, "Upload a new version to analyse it.")
    _refuse_if_active(db, repository)
    return analysis_out(enqueue(db, repository))


def enqueue(db: Session, repository: Repository, archive: str | None = None) -> Analysis:
    analysis = Analysis(repository_id=repository.id, branch=repository.branch, archive=archive)
    db.add(analysis)
    db.commit()
    run_analysis.send(str(analysis.id))
    return analysis


def latest_completed(db: Session, repository_ids: list[uuid.UUID]) -> dict[uuid.UUID, Analysis]:
    query = (
        select(Analysis)
        .distinct(Analysis.repository_id)
        .where(Analysis.repository_id.in_(repository_ids), Analysis.status == "completed")
        .order_by(Analysis.repository_id, Analysis.created_at.desc())
    )
    return {analysis.repository_id: analysis for analysis in db.scalars(query)}


def _active(db: Session, repository_ids: list[uuid.UUID]) -> dict[uuid.UUID, Analysis]:
    query = select(Analysis).where(
        Analysis.repository_id.in_(repository_ids), Analysis.status.in_(ACTIVE)
    )
    return {analysis.repository_id: analysis for analysis in db.scalars(query)}


def _refuse_if_active(db: Session, repository: Repository) -> None:
    fail_stale(db, repository.id)
    # Locks the row, so two quick clicks cannot start two analyses.
    db.execute(select(Repository.id).where(Repository.id == repository.id).with_for_update())
    if _active(db, [repository.id]):
        raise HTTPException(409, "An analysis of this repository is already running.")


def _branch(value: str | None) -> str | None:
    value = (value or "").strip()
    if value and not BRANCH.match(value):
        raise HTTPException(422, "This branch name is not valid.")
    return value or None


def _save(file: UploadFile) -> str:
    if file.file.read(4) != b"PK\x03\x04":
        raise HTTPException(422, "Choose a ZIP file.")
    file.file.seek(0)
    name = f"{uuid.uuid4()}.zip"
    path: Path = uploads_dir() / name
    with path.open("xb") as target:
        while chunk := file.file.read(_CHUNK):
            target.write(chunk)
    return name
