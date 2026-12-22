"""Background jobs. Start with: dramatiq sentinel_api.worker"""

from __future__ import annotations

import uuid

import dramatiq
from dramatiq.brokers.redis import RedisBroker

from . import logs
from .settings import get_settings

broker = RedisBroker(url=get_settings().redis_url)
dramatiq.set_broker(broker)
logs.configure()


@dramatiq.actor(max_retries=0, time_limit=get_settings().analysis_timeout_seconds * 1000)
def run_analysis(analysis_id: str) -> None:
    from .services.analysis import execute

    execute(uuid.UUID(analysis_id))


@dramatiq.actor(max_retries=0, time_limit=15 * 60 * 1000)
def run_review(review_id: str) -> None:
    from .ai.service import execute

    execute(uuid.UUID(review_id))
