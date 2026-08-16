"""Parses relative date expressions found on job boards / some news pages.

Examples handled: "2 hours ago", "Yesterday", "3 days ago", "just now",
"Posted 1 day ago". This is one rung in the date-extraction priority
ladder (spec section 10) and is intentionally conservative: anything it
cannot confidently parse returns None rather than a guess.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from src.utils.time import utcnow

_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\bjust now\b", re.IGNORECASE), "seconds:0"),
    (re.compile(r"(\d+)\s*second(s)?\s*ago", re.IGNORECASE), "seconds"),
    (re.compile(r"(\d+)\s*minute(s)?\s*ago", re.IGNORECASE), "minutes"),
    (re.compile(r"(\d+)\s*hour(s)?\s*ago", re.IGNORECASE), "hours"),
    (re.compile(r"(\d+)\s*day(s)?\s*ago", re.IGNORECASE), "days"),
    (re.compile(r"(\d+)\s*week(s)?\s*ago", re.IGNORECASE), "weeks"),
    (re.compile(r"\byesterday\b", re.IGNORECASE), "days:1"),
    (re.compile(r"\btoday\b", re.IGNORECASE), "days:0"),
]


def parse_relative_date(text: str, reference: datetime | None = None) -> datetime | None:
    """Attempt to parse a relative date phrase into an absolute UTC datetime.

    Returns None if the text does not match a known relative pattern -
    callers must not fabricate a date in that case.
    """
    if not text:
        return None
    reference = reference or utcnow()
    text = text.strip()

    for pattern, kind in _PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        if ":" in kind:
            unit, fixed_value = kind.split(":")
            value = int(fixed_value)
        else:
            unit = kind
            value = int(match.group(1))

        delta_kwargs = {unit: value}
        try:
            return reference - timedelta(**delta_kwargs)
        except TypeError:
            return None
    return None
