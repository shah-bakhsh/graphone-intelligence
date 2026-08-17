"""Reusable freshness engine (spec section 12).

Applies UTC normalization, future-timestamp rejection, and the 24h (or
configured) freshness window to any record with a candidate published_date.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from src.schemas.common import DateSource, FreshnessStatus
from src.utils.time import is_fresh, is_future, to_utc


@dataclass
class FreshnessResult:
    published_at: Optional[datetime]
    freshness_status: FreshnessStatus
    date_source: DateSource
    rejected_reason: Optional[str] = None


def evaluate_freshness(
    published_at: Optional[datetime],
    date_source: DateSource,
    window_hours: int = 24,
    future_tolerance_minutes: int = 5,
) -> FreshnessResult:
    """Evaluate freshness for a single candidate timestamp.

    - No date at all -> UNKNOWN (never assumed fresh).
    - Impossible/future date (beyond tolerance) -> rejected, UNKNOWN.
    - Within window_hours -> FRESH.
    - Otherwise -> STALE.
    """
    if published_at is None:
        return FreshnessResult(None, FreshnessStatus.UNKNOWN, DateSource.UNKNOWN, "no_date_available")

    normalized = to_utc(published_at)

    if is_future(normalized, tolerance_minutes=future_tolerance_minutes):
        return FreshnessResult(normalized, FreshnessStatus.UNKNOWN, date_source, "future_timestamp_rejected")

    status = FreshnessStatus.FRESH if is_fresh(normalized, window_hours) else FreshnessStatus.STALE
    return FreshnessResult(normalized, status, date_source, None)
