"""Request bodies and serialisers. Responses are built explicitly, field by field."""

from __future__ import annotations

from dataclasses import fields
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field, StringConstraints, field_validator
from sentinel_engine.config import CONDITIONS, Thresholds

from .models import Analysis, Finding, Repository

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
Password = Annotated[str, StringConstraints(min_length=10, max_length=200)]
Glob = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
SeverityName = Literal["critical", "high", "medium", "low", "info"]
Status = Literal["open", "in_progress", "resolved", "ignored", "false_positive"]
Email = Annotated[EmailStr, AfterValidator(str.lower)]


class Register(BaseModel):
    name: Name
    email: Email
    password: Password


class Login(BaseModel):
    email: Email
    password: str = Field(max_length=200)


class ProfileUpdate(BaseModel):
    name: Name


class PasswordChange(BaseModel):
    current: str = Field(max_length=200)
    new: Password


class AccountDelete(BaseModel):
    email: Email


class TokenCreate(BaseModel):
    name: Name


class AiSettings(BaseModel):
    provider: Literal["anthropic", "openai_compatible"]
    model: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
    key: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None


class RepositoryCreate(BaseModel):
    url: str = Field(max_length=300)
    branch: str | None = Field(default=None, max_length=200)
    private: bool = False


class RepositoryUpdate(BaseModel):
    name: Name | None = None
    branch: str | None = Field(default=None, max_length=200)
    thresholds: dict[str, int] | None = None
    exclude: list[Glob] | None = Field(default=None, max_length=100)

    @field_validator("thresholds")
    @classmethod
    def _known(cls, value: dict[str, int] | None) -> dict[str, int] | None:
        allowed = {f.name for f in fields(Thresholds)}
        for name, limit in (value or {}).items():
            if name not in allowed:
                raise ValueError(f"unknown threshold {name}")
            if not 1 <= limit <= 100_000:
                raise ValueError(f"{name} must be between 1 and 100000")
        return value


class DisableRule(BaseModel):
    reason: Reason


class ArchitectureRuleBody(BaseModel):
    key: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")]
    name: Name
    description: str = Field(default="", max_length=500)
    source: Glob
    target: Glob
    condition: Literal[CONDITIONS]  # type: ignore[valid-type]
    severity: SeverityName = "medium"
    enabled: bool = True


class StatusChange(BaseModel):
    status: Status
    note: str = Field(default="", max_length=500)


class BulkStatusChange(StatusChange):
    ids: list[str] = Field(min_length=1, max_length=200)


class ReviewRequest(BaseModel):
    kind: Literal["finding", "file", "architecture"]
    finding_id: str | None = None
    path: str | None = Field(default=None, max_length=1000)


def analysis_out(analysis: Analysis) -> dict[str, Any]:
    names = (
        "id", "repository_id", "status", "stage", "progress", "error", "branch", "commit_sha",
        "created_at", "started_at", "finished_at", "engine_version", "partial", "score", "summary",
        "counts", "tools", "limitations", "thresholds", "cancel_requested",
    )  # fmt: skip
    return {name: getattr(analysis, name) for name in names}


def repository_out(
    repository: Repository, latest: Analysis | None = None, active: Analysis | None = None
) -> dict[str, Any]:
    names = (
        "id",
        "name",
        "source",
        "url",
        "branch",
        "private",
        "thresholds",
        "exclude",
        "created_at",
    )
    return {
        **{name: getattr(repository, name) for name in names},
        "latest_analysis": analysis_out(latest) if latest else None,
        "active_analysis": analysis_out(active) if active else None,
    }


def finding_out(finding: Finding) -> dict[str, Any]:
    names = (
        "id", "repository_id", "rule_id", "title", "category", "severity", "origin", "source",
        "status", "path", "start_line", "end_line", "symbol", "message", "recommendation",
        "evidence", "confidence", "references", "data", "created_at", "last_seen_at", "updated_at",
    )  # fmt: skip
    return {name: getattr(finding, name) for name in names} | {
        "repository_name": finding.repository.name
    }
