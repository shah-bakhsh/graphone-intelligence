"""Deterministic fingerprinting utilities for deduplication."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

_TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "gclid", "fbclid", "ref", "ref_src", "igshid",
}


def normalize_url(url: str) -> str:
    """Normalize a URL for stable comparison/fingerprinting.

    - lowercases scheme/host
    - strips default ports, fragments, and known tracking query params
    - removes trailing slash (except root)
    - sorts remaining query params for stability
    """
    if not url:
        return ""
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower() or "https"
    netloc = parts.netloc.lower()
    netloc = re.sub(r":(80|443)$", "", netloc)

    path = parts.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")

    query_pairs = [
        (k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k.lower() not in _TRACKING_PARAMS
    ]
    query_pairs.sort()
    query = urlencode(query_pairs)

    return urlunsplit((scheme, netloc, path, query, ""))


def normalize_title(title: str) -> str:
    """Normalize a title string for fingerprinting: unicode NFKC, lowercase,
    collapsed whitespace, punctuation stripped."""
    if not title:
        return ""
    title = unicodedata.normalize("NFKC", title)
    title = title.lower()
    title = re.sub(r"[^\w\s]", "", title)
    title = re.sub(r"\s+", " ", title).strip()
    return title


def normalize_date_component(date_str: str | None) -> str:
    """Reduce a date string to a YYYY-MM-DD component for fingerprinting,
    tolerating None/empty input."""
    if not date_str:
        return ""
    return date_str[:10]


def fingerprint(source_url: str, title: str = "", published_date: str | None = None) -> str:
    """Compute a deterministic SHA-256 fingerprint for a record.

    fingerprint = sha256(normalized_url + normalized_title + normalized_date)
    """
    payload = "|".join([
        normalize_url(source_url),
        normalize_title(title),
        normalize_date_component(published_date),
    ])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def content_hash(text: str) -> str:
    """Hash of raw content, used for change detection / raw storage keys."""
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()
