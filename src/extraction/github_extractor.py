"""Extracts candidate GitHub repository URLs from paper text/HTML.

This module only *discovers candidate URLs* - it never asserts star counts
or repository validity itself. Validation and star-count retrieval are the
sole responsibility of src.crawlers.github_client, which hits the live
GitHub API (the authoritative source per spec section 7).
"""
from __future__ import annotations

import re

_GITHUB_URL_RE = re.compile(
    r"https?://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?<![.,)\]])"
)


def find_candidate_github_urls(text: str) -> list[str]:
    """Return de-duplicated candidate GitHub repo URLs found in free text
    (e.g. an arXiv abstract or a PapersWithCode description)."""
    if not text:
        return []
    seen: dict[str, None] = {}
    for match in _GITHUB_URL_RE.findall(text):
        cleaned = match.rstrip("/")
        seen.setdefault(cleaned, None)
    return list(seen.keys())
