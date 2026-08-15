"""Thin PostgreSQL-specific helpers (health checks, connection info).

Table definitions live in models.py; session/engine management lives in
database.py. This module holds Postgres-specific operational concerns.
"""
from __future__ import annotations

import logging

from sqlalchemy import text

from src.storage.database import get_engine

logger = logging.getLogger("graphone.storage.postgres")


async def check_connection() -> bool:
    """Return True if the configured PostgreSQL database is reachable."""
    engine = get_engine()
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:  # noqa: BLE001
        logger.error("PostgreSQL connection check failed: %s", exc)
        return False
