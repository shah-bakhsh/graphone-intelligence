"""Distributed deduplication using Redis SETNX-style locks + fingerprints.

The same URL can be discovered by multiple crawler workers concurrently.
`claim()` atomically checks-and-sets a fingerprint key so only one worker
proceeds to process a given record; others treat it as a duplicate. This
is safe across multiple crawler processes/nodes, not just within one.
"""
from __future__ import annotations

import logging
from typing import Optional, Protocol

logger = logging.getLogger("graphone.deduplication")


class RedisLike(Protocol):
    async def set(self, name: str, value: str, nx: bool = False, ex: Optional[int] = None) -> bool | None: ...
    async def exists(self, name: str) -> int: ...


class InMemoryDedupStore:
    """Fallback dedup store for environments without Redis (e.g. local
    demo mode). Not distributed - single-process only - but implements the
    same interface so pipelines don't need to branch on backend."""

    def __init__(self):
        self._seen: set[str] = set()

    async def set(self, name: str, value: str, nx: bool = False, ex: Optional[int] = None) -> bool | None:
        if nx and name in self._seen:
            return None
        self._seen.add(name)
        return True

    async def exists(self, name: str) -> int:
        return 1 if name in self._seen else 0


class Deduplicator:
    def __init__(self, store: RedisLike, lock_ttl_seconds: int = 300, key_prefix: str = "dedup:fp:"):
        self.store = store
        self.lock_ttl_seconds = lock_ttl_seconds
        self.key_prefix = key_prefix
        self.duplicate_count = 0

    async def claim(self, fingerprint: str) -> bool:
        """Attempt to atomically claim a fingerprint. Returns True if this
        call is the first to claim it (proceed with processing), False if
        it was already claimed (treat as duplicate)."""
        key = f"{self.key_prefix}{fingerprint}"
        acquired = await self.store.set(key, "1", nx=True, ex=self.lock_ttl_seconds)
        if not acquired:
            self.duplicate_count += 1
            logger.debug("duplicate detected fingerprint=%s", fingerprint)
            return False
        return True
