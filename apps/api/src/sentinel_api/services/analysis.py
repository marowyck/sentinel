"""Run one queued analysis, with progress, cancellation and clean failure."""

from __future__ import annotations

import logging
import tempfile
import uuid
from datetime import timedelta
from pathlib import Path

from dramatiq.middleware import Interrupt
from sentinel_engine.config import ArchitectureRule as EngineRule
from sentinel_engine.config import Config, ConfigError, load
from sentinel_engine.pipeline import Options, analyse
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from ..crypto import decrypt
from ..db import new_session
from ..models import Analysis, ArchitectureRule, DisabledRule, Repository, User, now
from ..settings import get_settings
from . import findings
from .ingest import Checkout, IngestError, clone, extract_zip

log = logging.getLogger("sentinel.analysis")
ACTIVE = ("queued", "running")
_MAX_ATTEMPTS = 3
_STALE_AFTER = timedelta(minutes=15)


class Cancelled(Exception):
    pass


def uploads_dir() -> Path:
    path = get_settings().data_dir / "uploads"
    path.mkdir(parents=True, exist_ok=True)
    return path


def execute(analysis_id: uuid.UUID) -> None:
    with new_session() as db:
        analysis = db.get(Analysis, analysis_id)
        if analysis is None or analysis.status not in ACTIVE:
            return
        analysis.attempts += 1
        if analysis.attempts > _MAX_ATTEMPTS:
            _finish(
                db, analysis, "failed", "The worker stopped several times during this analysis."
            )
            return
        analysis.status, analysis.started_at, analysis.error = "running", now(), None
        analysis.heartbeat_at = now()
        db.commit()
        log.info("analysis started", extra={"analysis_id": str(analysis_id)})
        try:
            _run(db, analysis)
        except Cancelled:
            db.rollback()
            _finish(db, analysis, "cancelled", None)
        except (IngestError, ConfigError) as error:
            db.rollback()
            _finish(db, analysis, "failed", str(error))
        except Interrupt:  # raised by the worker, not a subclass of Exception
            db.rollback()
            _finish(db, analysis, "failed", "The analysis took too long and was stopped.")
        except Exception:
            log.exception("analysis crashed", extra={"analysis_id": str(analysis_id)})
            db.rollback()
            _finish(db, analysis, "failed", "Something went wrong in Sentinel. You can try again.")


def _run(db: Session, analysis: Analysis) -> None:
    repository = analysis.repository
    with tempfile.TemporaryDirectory(prefix="sentinel-work-") as directory:
        root = Path(directory, "source")
        _report(analysis.id, "fetching", 1)
        checkout = _fetch(db, analysis, repository, root)
        config = _config(db, repository, root)
        options = Options(
            suppressed=findings.suppressed_fingerprints(db, repository.id), sources=True
        )
        db.commit()  # do not hold a transaction open while the engine works
        result = analyse(root, config, options, lambda s, p: _report(analysis.id, s, p))
    db.refresh(analysis)
    if checkout:
        analysis.commit_sha, analysis.branch = checkout.commit, checkout.branch
    for name in ("engine_version", "partial", "score", "summary", "tools", "limitations",
                 "thresholds", "inventory", "files", "graph", "architecture"):  # fmt: skip
        setattr(analysis, name, result[name])
    findings.record(db, analysis, result)
    _finish(db, analysis, "completed", None)
    if analysis.archive:
        (uploads_dir() / analysis.archive).unlink(missing_ok=True)


def _fetch(db: Session, analysis: Analysis, repository: Repository, root: Path) -> Checkout | None:
    if repository.source == "github":
        owner = db.get_one(User, repository.owner_id)
        token = decrypt(owner.github_token) if repository.private and owner.github_token else None
        return clone(repository.url or "", analysis.branch or repository.branch, token, root)
    archive = uploads_dir() / (analysis.archive or "missing")
    if not archive.is_file():
        raise IngestError("The uploaded file is gone. Upload it again.")
    root.mkdir()
    extract_zip(archive, root)
    return None


def _config(db: Session, repository: Repository, root: Path) -> Config:
    """The repository's own file first, then what was set in the interface."""
    config = load(root)
    config.merge({"thresholds": repository.thresholds, "exclude": repository.exclude})
    disabled = select(DisabledRule.rule_id).where(DisabledRule.repository_id == repository.id)
    config.disabled_rules.update(db.scalars(disabled))
    rules = select(ArchitectureRule).where(
        ArchitectureRule.repository_id == repository.id, ArchitectureRule.enabled
    )
    config.architecture.extend(
        EngineRule(r.key, r.name, r.source, r.target, r.condition, r.severity, r.description)
        for r in db.scalars(rules)
    )
    return config


def _report(analysis_id: uuid.UUID, stage: str, progress: int) -> None:
    """Uses its own transaction, so the interface sees progress at once."""
    with new_session() as db:
        statement = (
            update(Analysis)
            .where(Analysis.id == analysis_id)
            .values(stage=stage, progress=progress, heartbeat_at=now())
            .returning(Analysis.cancel_requested)
        )
        cancelled = db.scalar(statement)
        db.commit()
    if cancelled is not False:  # None means that the repository was deleted
        raise Cancelled


def _finish(db: Session, analysis: Analysis, status: str, error: str | None) -> None:
    identifier = analysis.id
    changed = db.execute(
        update(Analysis)
        .where(Analysis.id == identifier)
        .values(
            status=status, error=error, finished_at=now(),
            progress=100 if status == "completed" else Analysis.progress,
            stage="done" if status == "completed" else Analysis.stage,
        )
    )  # fmt: skip
    db.commit()
    if changed.rowcount:
        set_committed_value(analysis, "status", status)
    log.info("analysis finished", extra={"analysis_id": str(identifier), "status": status})


def fail_stale(db: Session, repository_id: uuid.UUID) -> None:
    """A worker that died cannot report it, so the next reader does."""
    db.execute(
        update(Analysis)
        .where(
            Analysis.repository_id == repository_id,
            Analysis.status == "running",
            Analysis.heartbeat_at < now() - _STALE_AFTER,
        )
        .values(status="failed", finished_at=now(), error="The worker stopped responding.")
    )
    db.commit()


def discard_uploads(names: list[str]) -> None:
    for name in names:
        (uploads_dir() / name).unlink(missing_ok=True)
