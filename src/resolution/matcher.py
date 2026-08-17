"""Fuzzy matching against the canonical entity registry using RapidFuzz."""
from __future__ import annotations

from dataclasses import dataclass

from rapidfuzz import fuzz, process

from src.resolution.aliases import AliasRegistry
from src.resolution.normalizer import normalize_entity_name


@dataclass
class FuzzyMatch:
    canonical_name: str
    score: float  # 0.0 - 1.0


def fuzzy_match(raw_name: str, registry: AliasRegistry) -> FuzzyMatch | None:
    """Return the best fuzzy match against known aliases, or None if the
    registry has no entries. Score is normalized to 0.0-1.0 (RapidFuzz's
    token_sort_ratio is 0-100)."""
    if not registry.alias_to_canonical:
        return None

    normalized = normalize_entity_name(raw_name)
    choices = list(registry.alias_to_canonical.keys())
    best = process.extractOne(normalized, choices, scorer=fuzz.token_sort_ratio)
    if not best:
        return None
    matched_alias, score, _ = best
    canonical = registry.alias_to_canonical[matched_alias]
    return FuzzyMatch(canonical_name=canonical, score=score / 100.0)
