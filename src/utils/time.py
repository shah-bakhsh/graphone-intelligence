"""Time utilities: UTC normalization and freshness math.

Every timestamp stored or compared in this system MUST be timezone-aware
UTC. Naive datetimes are a common source of subtle freshness bugs, so this
module is the single place where naive -> aware conversion happens.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone


def utcnow() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def to_utc(dt: datetime) -> datetime:
    """Normalize any datetime to timezone-aware UTC.

    Naive datetimes are assumed to already be UTC (a documented assumption -
    date extractors should prefer sources with explicit timezone info and
    fall back to this only when no timezone marker is present).
    """
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def is_future(dt: datetime, tolerance_minutes: int = 5) -> bool:
    """Return True if `dt` is further in the future than the given tolerance.

    A small tolerance absorbs clock skew between the source and this system.
    """
    dt = to_utc(dt)
    return dt > utcnow() + timedelta(minutes=tolerance_minutes)


def hours_since(dt: datetime) -> float:
    """Return the number of hours elapsed since `dt` (UTC-normalized)."""
    dt = to_utc(dt)
    delta = utcnow() - dt
    return delta.total_seconds() / 3600.0


def is_fresh(dt: datetime, window_hours: int = 24) -> bool:
    """Return True if `dt` falls within the freshness window.

    Boundary policy (documented per spec section 12/31): a timestamp exactly
    at the window boundary (e.g. exactly 24h00m00s old) is considered FRESH.
    Anything strictly beyond the window is stale. This uses `<=` deliberately.
    """
    dt = to_utc(dt)
    return (utcnow() - dt) <= timedelta(hours=window_hours)
