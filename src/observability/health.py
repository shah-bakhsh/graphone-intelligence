"""Lightweight health-check aggregator for Docker/orchestration probes."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class HealthStatus:
    postgres_ok: bool
    redis_ok: bool

    @property
    def healthy(self) -> bool:
        return self.postgres_ok and self.redis_ok


async def check_health() -> HealthStatus:
    from src.storage.postgres import check_connection
    from src.storage.redis import get_redis_or_fallback
    from src.deduplication.deduplicator import InMemoryDedupStore

    postgres_ok = await check_connection()

    redis_client = await get_redis_or_fallback()
    redis_ok = not isinstance(redis_client, InMemoryDedupStore)

    return HealthStatus(postgres_ok=postgres_ok, redis_ok=redis_ok)
