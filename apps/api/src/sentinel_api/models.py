"""Database schema."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    type_annotation_map = {
        datetime: DateTime(timezone=True),
        dict[str, Any]: JSONB,
        list[Any]: JSONB,
    }


class Identified:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(default=now)


def _cascade(target: str) -> ForeignKey:
    return ForeignKey(target, ondelete="CASCADE")


class User(Identified, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str | None] = mapped_column(String(255))
    github_id: Mapped[int | None] = mapped_column(unique=True)
    github_login: Mapped[str | None] = mapped_column(String(100))
    github_token: Mapped[str | None] = mapped_column(Text)  # encrypted
    ai_provider: Mapped[str | None] = mapped_column(String(30))
    ai_model: Mapped[str | None] = mapped_column(String(100))
    ai_key: Mapped[str | None] = mapped_column(Text)  # encrypted


class LoginSession(Identified, Base):
    __tablename__ = "sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    csrf_token: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime]
    user: Mapped[User] = relationship()


class ApiToken(Identified, Base):
    __tablename__ = "api_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    prefix: Mapped[str] = mapped_column(String(12))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    last_used_at: Mapped[datetime | None]
    user: Mapped[User] = relationship()


class Repository(Identified, Base):
    __tablename__ = "repositories"

    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    source: Mapped[str] = mapped_column(String(20))  # github or upload
    url: Mapped[str | None] = mapped_column(String(300))
    branch: Mapped[str | None] = mapped_column(String(200))
    private: Mapped[bool] = mapped_column(default=False)
    thresholds: Mapped[dict[str, Any]] = mapped_column(default=dict)
    exclude: Mapped[list[Any]] = mapped_column(default=list)


class DisabledRule(Identified, Base):
    __tablename__ = "disabled_rules"
    __table_args__ = (UniqueConstraint("repository_id", "rule_id"),)

    repository_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("repositories.id"))
    rule_id: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(String(500))


class ArchitectureRule(Identified, Base):
    __tablename__ = "architecture_rules"
    __table_args__ = (UniqueConstraint("repository_id", "key"),)

    repository_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("repositories.id"))
    key: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(500), default="")
    source: Mapped[str] = mapped_column(String(300))
    target: Mapped[str] = mapped_column(String(300))
    condition: Mapped[str] = mapped_column(String(30))
    severity: Mapped[str] = mapped_column(String(10))
    enabled: Mapped[bool] = mapped_column(default=True)


class Analysis(Identified, Base):
    __tablename__ = "analyses"
    __table_args__ = (Index("ix_analyses_repository_created", "repository_id", "created_at"),)

    repository_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("repositories.id"))
    status: Mapped[str] = mapped_column(String(12), default="queued")
    stage: Mapped[str] = mapped_column(String(30), default="queued")
    progress: Mapped[int] = mapped_column(default=0)
    cancel_requested: Mapped[bool] = mapped_column(default=False)
    attempts: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None] = mapped_column(String(500))
    branch: Mapped[str | None] = mapped_column(String(200))
    commit_sha: Mapped[str | None] = mapped_column(String(40))
    archive: Mapped[str | None] = mapped_column(String(100))
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
    heartbeat_at: Mapped[datetime | None]
    engine_version: Mapped[str | None] = mapped_column(String(20))
    partial: Mapped[bool] = mapped_column(default=False)
    score: Mapped[dict[str, Any]] = mapped_column(default=dict)
    summary: Mapped[dict[str, Any]] = mapped_column(default=dict)
    counts: Mapped[dict[str, Any]] = mapped_column(default=dict)
    tools: Mapped[list[Any]] = mapped_column(default=list)
    limitations: Mapped[list[Any]] = mapped_column(default=list)
    thresholds: Mapped[dict[str, Any]] = mapped_column(default=dict)
    inventory: Mapped[dict[str, Any]] = mapped_column(default=dict, deferred=True)
    files: Mapped[list[Any]] = mapped_column(default=list, deferred=True)
    graph: Mapped[dict[str, Any]] = mapped_column(default=dict, deferred=True)
    architecture: Mapped[dict[str, Any]] = mapped_column(default=dict, deferred=True)
    repository: Mapped[Repository] = relationship()


class Finding(Identified, Base):
    """Current state of a problem. Its identity survives across analyses."""

    __tablename__ = "findings"
    __table_args__ = (
        UniqueConstraint("repository_id", "fingerprint"),
        Index("ix_findings_repository_status", "repository_id", "status"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("repositories.id"))
    fingerprint: Mapped[str] = mapped_column(String(32))
    rule_id: Mapped[str] = mapped_column(String(20), index=True)
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(20))
    severity: Mapped[str] = mapped_column(String(10))
    origin: Mapped[str] = mapped_column(String(15))
    source: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(15), default="open")
    path: Mapped[str] = mapped_column(Text)
    start_line: Mapped[int]
    end_line: Mapped[int]
    symbol: Mapped[str] = mapped_column(Text, default="")
    message: Mapped[str] = mapped_column(Text)
    recommendation: Mapped[str] = mapped_column(Text)
    evidence: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float]
    references: Mapped[list[Any]] = mapped_column(default=list)
    data: Mapped[dict[str, Any]] = mapped_column(default=dict)
    last_seen_at: Mapped[datetime] = mapped_column(default=now)
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now)
    repository: Mapped[Repository] = relationship()


class AnalysisFinding(Base):
    """What one analysis saw, kept so that old reports stay reproducible."""

    __tablename__ = "analysis_findings"

    analysis_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("analyses.id"), primary_key=True)
    finding_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, _cascade("findings.id"), primary_key=True, index=True
    )
    severity: Mapped[str] = mapped_column(String(10))
    path: Mapped[str] = mapped_column(Text)
    start_line: Mapped[int]
    end_line: Mapped[int]
    message: Mapped[str] = mapped_column(Text)
    finding: Mapped[Finding] = relationship()


class FindingEvent(Identified, Base):
    __tablename__ = "finding_events"

    finding_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("findings.id"), index=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    kind: Mapped[str] = mapped_column(String(20))
    from_status: Mapped[str | None] = mapped_column(String(15))
    to_status: Mapped[str | None] = mapped_column(String(15))
    note: Mapped[str] = mapped_column(String(1000), default="")
    actor: Mapped[User | None] = relationship()


class SourceFile(Base):
    """Redacted source of files with findings, for the latest analysis only."""

    __tablename__ = "source_files"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, _cascade("repositories.id"), primary_key=True
    )
    path: Mapped[str] = mapped_column(Text, primary_key=True)
    content: Mapped[str] = mapped_column(Text)


class AiReview(Identified, Base):
    __tablename__ = "ai_reviews"

    repository_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("repositories.id"), index=True)
    finding_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _cascade("findings.id"))
    kind: Mapped[str] = mapped_column(String(20))  # finding, file or architecture
    path: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="queued")
    error: Mapped[str | None] = mapped_column(String(500))
    provider: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(100))
    result: Mapped[dict[str, Any]] = mapped_column(default=dict)
    context: Mapped[dict[str, Any]] = mapped_column(default=dict)  # what was sent, in outline
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    cost_usd: Mapped[float | None]
    finished_at: Mapped[datetime | None]
