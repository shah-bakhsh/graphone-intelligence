"""Redis client factory. Falls back to an in-memory dedup store when Redis
is unreachable (e.g. local demo mode without a running Redis server) so
the rest of the pipeline can proceed without a hard dependency."""
from __future__ import annotations

import logging

from src.deduplication.deduplicator import InMemoryDedupStore
from src.utils.config import Settings, get_settings

logger = logging.getLogger("graphone.storage.redis")


async def get_redis_or_fallback(settings: Settings | None = None):
    """Return a redis.asyncio client if reachable, otherwise an
    InMemoryDedupStore implementing the same minimal interface."""
    settings = settings or get_settings()
    try:
        import redis.asyncio as aioredis

        client = aioredis.from_url(settings.redis_url, decode_responses=True)
        await client.ping()
        return client
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis unavailable (%s); falling back to in-memory dedup store. "
                        "This is NOT distributed-safe - fine for demo mode only.", exc)
        return InMemoryDedupStore()
