"""String normalization pipeline for entity resolution (spec section 19)."""
from __future__ import annotations

import re
import unicodedata

_PUNCTUATION_RE = re.compile(r"[^\w\s]")
_WHITESPACE_RE = re.compile(r"\s+")
_LEGAL_SUFFIXES = re.compile(
    r"\b(inc|inc\.|llc|llc\.|ltd|ltd\.|corp|corp\.|corporation|co|co\.|gmbh|plc)\b", re.IGNORECASE
)


def normalize_entity_name(raw: str) -> str:
    """Unicode normalize -> lowercase -> strip legal suffixes -> strip
    punctuation -> collapse whitespace. Deterministic and side-effect free."""
    if not raw:
        return ""
    text = unicodedata.normalize("NFKC", raw)
    text = text.lower()
    text = _LEGAL_SUFFIXES.sub("", text)
    text = _PUNCTUATION_RE.sub(" ", text)
    text = _WHITESPACE_RE.sub(" ", text).strip()
    return text
