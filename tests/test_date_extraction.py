"""Tests for the date-extraction priority ladder and relative date parsing."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from src.extraction.date_extractor import extract_publication_date
from src.extraction.relative_date_parser import parse_relative_date
from src.schemas.common import DateSource


def test_relative_date_hours_ago():
    ref = datetime(2026, 8, 15, 12, 0, 0, tzinfo=timezone.utc)
    result = parse_relative_date("Posted 2 hours ago", reference=ref)
    assert result == ref - timedelta(hours=2)


def test_relative_date_yesterday():
    ref = datetime(2026, 8, 15, 12, 0, 0, tzinfo=timezone.utc)
    result = parse_relative_date("Yesterday", reference=ref)
    assert result == ref - timedelta(days=1)


def test_relative_date_unparseable_returns_none():
    assert parse_relative_date("sometime in the misty past") is None


def test_relative_date_empty_returns_none():
    assert parse_relative_date("") is None


def test_json_ld_date_extraction():
    html = """
    <html><head>
    <script type="application/ld+json">
    {"@type": "NewsArticle", "datePublished": "2026-08-14T10:30:00Z"}
    </script>
    </head><body>Some article text</body></html>
    """
    dt, source = extract_publication_date(html)
    assert source == DateSource.JSON_LD
    assert dt == datetime(2026, 8, 14, 10, 30, 0, tzinfo=timezone.utc)


def test_meta_tag_date_extraction():
    html = """
    <html><head>
    <meta property="article:published_time" content="2026-08-14T10:30:00Z" />
    </head><body>Article body</body></html>
    """
    dt, source = extract_publication_date(html)
    assert source == DateSource.META_TAG
    assert dt.year == 2026 and dt.month == 8 and dt.day == 14


def test_time_tag_date_extraction():
    html = '<html><body><time datetime="2026-08-14T10:30:00Z">Aug 14</time></body></html>'
    dt, source = extract_publication_date(html)
    assert source == DateSource.TIME_TAG


def test_visible_text_date_extraction():
    html = "<html><body>Published on August 14, 2026 by staff writer</body></html>"
    dt, source = extract_publication_date(html)
    assert source == DateSource.VISIBLE_TEXT
    assert dt.year == 2026 and dt.month == 8 and dt.day == 14


def test_missing_date_returns_unknown():
    html = "<html><body>No date information anywhere in this page.</body></html>"
    dt, source = extract_publication_date(html)
    assert dt is None
    assert source == DateSource.UNKNOWN


def test_priority_json_ld_wins_over_meta():
    html = """
    <html><head>
    <script type="application/ld+json">
    {"datePublished": "2026-01-01T00:00:00Z"}
    </script>
    <meta property="article:published_time" content="2026-06-06T00:00:00Z" />
    </head><body>text</body></html>
    """
    dt, source = extract_publication_date(html)
    assert source == DateSource.JSON_LD
    assert dt.month == 1


def test_source_and_last_seen_heuristics_used_as_final_fallback():
    html = "<html><body>no date here</body></html>"
    fallback_dt = datetime(2026, 1, 1, tzinfo=timezone.utc)
    dt, source = extract_publication_date(html, source_heuristic=lambda: fallback_dt)
    assert source == DateSource.SOURCE_HEURISTIC
    assert dt == fallback_dt
