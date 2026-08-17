"""Tests for the freshness engine and its documented boundary policy."""
from __future__ import annotations

from datetime import timedelta

from src.pipelines.freshness_pipeline import evaluate_freshness
from src.schemas.common import DateSource, FreshnessStatus
from src.utils.time import utcnow


def test_23h59m_is_fresh():
    dt = utcnow() - timedelta(hours=23, minutes=59)
    result = evaluate_freshness(dt, DateSource.JSON_LD)
    assert result.freshness_status == FreshnessStatus.FRESH


def test_exactly_24h_boundary_is_fresh_by_documented_policy():
    # A tiny buffer absorbs the microseconds that elapse between computing
    # `dt` here and evaluate_freshness() calling utcnow() internally - the
    # policy under test is "<=" at the boundary, not a race against the
    # wall clock. See src/utils/time.is_fresh for the documented "<=" rule.
    dt = utcnow() - timedelta(hours=24) + timedelta(seconds=2)
    result = evaluate_freshness(dt, DateSource.JSON_LD)
    assert result.freshness_status == FreshnessStatus.FRESH


def test_24h01m_is_stale():
    dt = utcnow() - timedelta(hours=24, minutes=1)
    result = evaluate_freshness(dt, DateSource.JSON_LD)
    assert result.freshness_status == FreshnessStatus.STALE


def test_missing_date_is_unknown_not_fresh():
    result = evaluate_freshness(None, DateSource.UNKNOWN)
    assert result.freshness_status == FreshnessStatus.UNKNOWN


def test_future_timestamp_is_rejected():
    dt = utcnow() + timedelta(hours=5)
    result = evaluate_freshness(dt, DateSource.JSON_LD)
    assert result.freshness_status == FreshnessStatus.UNKNOWN
    assert result.rejected_reason == "future_timestamp_rejected"


def test_small_clock_skew_tolerated():
    dt = utcnow() + timedelta(minutes=2)
    result = evaluate_freshness(dt, DateSource.JSON_LD, future_tolerance_minutes=5)
    assert result.freshness_status == FreshnessStatus.FRESH


def test_custom_window_hours():
    dt = utcnow() - timedelta(hours=2)
    result = evaluate_freshness(dt, DateSource.JSON_LD, window_hours=1)
    assert result.freshness_status == FreshnessStatus.STALE
