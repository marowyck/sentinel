"""Rule catalogue, disabled rules and custom architecture rules."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from sentinel_engine.config import Thresholds
from sentinel_engine.rules import specs
from sentinel_engine.score import HALF_POINTS, HEURISTIC_FACTOR, SEVERITY_POINTS, WEIGHTS
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..deps import CurrentUser, Db, OwnRepository
from ..models import ArchitectureRule, DisabledRule
from ..schemas import ArchitectureRuleBody, DisableRule
from ..services.findings import restore_rule, suppress_rule

router = APIRouter(tags=["rules"])
_MAX_RULES = 100
_FIELDS = ("key", "name", "description", "source", "target", "condition", "severity", "enabled")


@router.get("/rules")
def catalogue() -> dict[str, Any]:
    """Public on purpose: the landing page and the documentation read it."""
    defaults = Thresholds()
    return {
        "rules": [spec.to_dict() for spec in specs()],
        "thresholds": {name: getattr(defaults, name) for name in Thresholds.__slots__},
        "score": {
            "weights": WEIGHTS, "severity_points": SEVERITY_POINTS, "half_points": HALF_POINTS,
            "heuristic_factor": HEURISTIC_FACTOR,
        },
    }  # fmt: skip


@router.get("/repositories/{repository_id}/disabled-rules")
def list_disabled(repository: OwnRepository, db: Db) -> list[dict[str, Any]]:
    query = select(DisabledRule).where(DisabledRule.repository_id == repository.id)
    names = ("rule_id", "reason", "created_at")
    return [{name: getattr(rule, name) for name in names} for rule in db.scalars(query)]


@router.put("/repositories/{repository_id}/disabled-rules/{rule_id}", status_code=204)
def disable_rule(
    rule_id: str, body: DisableRule, repository: OwnRepository, user: CurrentUser, db: Db
) -> None:
    if rule_id not in {spec.id for spec in specs()}:
        raise HTTPException(404, "Rule not found.")
    rule = _disabled(db, repository.id, rule_id)
    if rule:
        rule.reason = body.reason
    else:
        db.add(DisabledRule(repository_id=repository.id, rule_id=rule_id, reason=body.reason))
        suppress_rule(db, repository.id, rule_id, user, body.reason)
    db.commit()


@router.delete("/repositories/{repository_id}/disabled-rules/{rule_id}", status_code=204)
def enable_rule(rule_id: str, repository: OwnRepository, user: CurrentUser, db: Db) -> None:
    rule = _disabled(db, repository.id, rule_id)
    if rule is None:
        raise HTTPException(404, "This rule is not disabled.")
    db.delete(rule)
    restore_rule(db, repository.id, rule_id, user)
    db.commit()


def _disabled(db: Db, repository_id: uuid.UUID, rule_id: str) -> DisabledRule | None:
    return db.scalar(
        select(DisabledRule).where(
            DisabledRule.repository_id == repository_id, DisabledRule.rule_id == rule_id
        )
    )


@router.get("/repositories/{repository_id}/architecture-rules")
def list_architecture(repository: OwnRepository, db: Db) -> list[dict[str, Any]]:
    query = (
        select(ArchitectureRule)
        .where(ArchitectureRule.repository_id == repository.id)
        .order_by(ArchitectureRule.key)
    )
    return [_out(rule) for rule in db.scalars(query)]


@router.post("/repositories/{repository_id}/architecture-rules", status_code=201)
def create_architecture(
    body: ArchitectureRuleBody, repository: OwnRepository, db: Db
) -> dict[str, Any]:
    query = select(func.count()).where(ArchitectureRule.repository_id == repository.id)
    if (db.scalar(query) or 0) >= _MAX_RULES:
        raise HTTPException(400, f"A repository can have up to {_MAX_RULES} architecture rules.")
    rule = ArchitectureRule(repository_id=repository.id, **body.model_dump())
    db.add(rule)
    return _save(db, rule)


@router.put("/repositories/{repository_id}/architecture-rules/{rule_id}")
def update_architecture(
    rule_id: uuid.UUID, body: ArchitectureRuleBody, repository: OwnRepository, db: Db
) -> dict[str, Any]:
    rule = _architecture(db, repository.id, rule_id)
    for name, value in body.model_dump().items():
        setattr(rule, name, value)
    return _save(db, rule)


@router.delete("/repositories/{repository_id}/architecture-rules/{rule_id}", status_code=204)
def delete_architecture(rule_id: uuid.UUID, repository: OwnRepository, db: Db) -> None:
    db.delete(_architecture(db, repository.id, rule_id))
    db.commit()


def _architecture(db: Db, repository_id: uuid.UUID, rule_id: uuid.UUID) -> ArchitectureRule:
    rule = db.get(ArchitectureRule, rule_id)
    if rule is None or rule.repository_id != repository_id:
        raise HTTPException(404, "Architecture rule not found.")
    return rule


def _save(db: Db, rule: ArchitectureRule) -> dict[str, Any]:
    try:
        db.commit()
    except IntegrityError as error:
        raise HTTPException(409, "Another rule already uses this identifier.") from error
    return _out(rule)


def _out(rule: ArchitectureRule) -> dict[str, Any]:
    return {"id": rule.id} | {name: getattr(rule, name) for name in _FIELDS}
