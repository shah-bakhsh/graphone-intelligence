"""Publication-date extraction using a strict priority ladder.

Priority (spec section 10):
  1. JSON-LD (schema.org NewsArticle/JobPosting datePublished)
  2. meta/article metadata (article:published_time etc.)
  3. OpenGraph
  4. <time datetime> tag
  5. visible publication date text (regex over common phrasings)
  6. relative date text ("2 hours ago")
  7. source-specific heuristic (caller-supplied override)
  8. last-seen heuristic (caller-supplied: first-crawled timestamp)

If no rung yields a confident result, the extractor returns
(None, DateSource.UNKNOWN) rather than guessing - callers must treat that as
"cannot establish freshness" per the anti-hallucination rule.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Callable, Optional

from bs4 import BeautifulSoup
from dateutil import parser as dateutil_parser

from src.extraction.relative_date_parser import parse_relative_date
from src.schemas.common import DateSource
from src.utils.time import to_utc

_VISIBLE_DATE_PATTERNS = [
    re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|"
               r"November|December)\s+\d{1,2},?\s+\d{4}\b"),
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(r"\b\d{1,2}/\d{1,2}/\d{4}\b"),
]


def _safe_parse(value: str) -> Optional[datetime]:
    try:
        dt = dateutil_parser.parse(value)
        return to_utc(dt)
    except (ValueError, OverflowError, TypeError):
        return None


def _from_json_ld(soup: BeautifulSoup) -> Optional[datetime]:
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "{}")
        except (json.JSONDecodeError, TypeError):
            continue
        candidates = data if isinstance(data, list) else [data]
        for entry in candidates:
            if not isinstance(entry, dict):
                continue
            for key in ("datePublished", "dateCreated", "uploadDate"):
                if key in entry:
                    dt = _safe_parse(str(entry[key]))
                    if dt:
                        return dt
    return None


def _from_meta_tags(soup: BeautifulSoup) -> Optional[datetime]:
    meta_names = [
        ("property", "article:published_time"),
        ("name", "article:published_time"),
        ("name", "publish-date"),
        ("name", "date"),
        ("name", "sailthru.date"),
        ("itemprop", "datePublished"),
    ]
    for attr, value in meta_names:
        tag = soup.find("meta", attrs={attr: value})
        if tag and tag.get("content"):
            dt = _safe_parse(tag["content"])
            if dt:
                return dt
    return None


def _from_opengraph(soup: BeautifulSoup) -> Optional[datetime]:
    tag = soup.find("meta", attrs={"property": "og:updated_time"})
    if tag and tag.get("content"):
        dt = _safe_parse(tag["content"])
        if dt:
            return dt
    return None


def _from_time_tag(soup: BeautifulSoup) -> Optional[datetime]:
    tag = soup.find("time")
    if tag:
        raw = tag.get("datetime") or tag.get_text(strip=True)
        if raw:
            dt = _safe_parse(raw)
            if dt:
                return dt
    return None


def _from_visible_text(soup: BeautifulSoup) -> Optional[datetime]:
    text = soup.get_text(" ", strip=True)
    for pattern in _VISIBLE_DATE_PATTERNS:
        match = pattern.search(text)
        if match:
            dt = _safe_parse(match.group(0))
            if dt:
                return dt
    return None


def extract_publication_date(
    html: str,
    source_heuristic: Optional[Callable[[], Optional[datetime]]] = None,
    last_seen_heuristic: Optional[Callable[[], Optional[datetime]]] = None,
) -> tuple[Optional[datetime], DateSource]:
    """Run the full priority ladder against a raw HTML page.

    `source_heuristic` and `last_seen_heuristic` let call sites plug in
    adapter-specific fallbacks (rungs 7 and 8) without this module needing
    to know about every source.
    """
    soup = BeautifulSoup(html, "lxml") if html else BeautifulSoup("", "lxml")

    ladder: list[tuple[Callable[[], Optional[datetime]], DateSource]] = [
        (lambda: _from_json_ld(soup), DateSource.JSON_LD),
        (lambda: _from_meta_tags(soup), DateSource.META_TAG),
        (lambda: _from_opengraph(soup), DateSource.OPENGRAPH),
        (lambda: _from_time_tag(soup), DateSource.TIME_TAG),
        (lambda: _from_visible_text(soup), DateSource.VISIBLE_TEXT),
        (lambda: parse_relative_date(soup.get_text(" ", strip=True)), DateSource.RELATIVE_TEXT),
    ]
    if source_heuristic:
        ladder.append((source_heuristic, DateSource.SOURCE_HEURISTIC))
    if last_seen_heuristic:
        ladder.append((last_seen_heuristic, DateSource.LAST_SEEN_HEURISTIC))

    for fn, source in ladder:
        try:
            result = fn()
        except Exception:  # noqa: BLE001 - a single rung failing must not break the ladder
            result = None
        if result is not None:
            return to_utc(result), source

    return None, DateSource.UNKNOWN
