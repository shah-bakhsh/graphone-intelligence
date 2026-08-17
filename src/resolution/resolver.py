"""Entity resolution pipeline: raw string -> canonical entity + audit log entry.

raw string -> normalize -> alias exact match -> fuzzy match -> confidence
score -> decision (automatic / review / unresolved) -> canonical entity
(or None) + EntityMappingLog record for auditability (spec section 20).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from src.resolution.aliases import AliasRegistry
from src.resolution.confidence import ConfidenceThresholds, ResolutionDecision
from src.resolution.matcher import fuzzy_match
from src.utils.time import utcnow


@dataclass
class EntityMappingLogEntry:
    raw_name: str
    canonical_name: Optional[str]
    method: str  # "alias" | "fuzzy" | "unresolved"
    confidence: float
    decision: ResolutionDecision
    timestamp: datetime


@dataclass
class ResolutionResult:
    canonical_name: Optional[str]
    log_entry: EntityMappingLogEntry


def resolve_entity(
    raw_name: str,
    registry: AliasRegistry,
    thresholds: ConfidenceThresholds | None = None,
) -> ResolutionResult:
    """Resolve a raw entity name to a canonical name, never auto-mapping
    low-confidence matches (spec: "Never automatically map low-confidence
    matches")."""
    thresholds = thresholds or ConfidenceThresholds()
    now = utcnow()

    exact = registry.lookup_exact(raw_name)
    if exact:
        entry = EntityMappingLogEntry(
            raw_name=raw_name, canonical_name=exact, method="alias",
            confidence=1.0, decision=ResolutionDecision.AUTOMATIC, timestamp=now,
        )
        return ResolutionResult(canonical_name=exact, log_entry=entry)

    match = fuzzy_match(raw_name, registry)
    if not match:
        entry = EntityMappingLogEntry(
            raw_name=raw_name, canonical_name=None, method="unresolved",
            confidence=0.0, decision=ResolutionDecision.UNRESOLVED, timestamp=now,
        )
        return ResolutionResult(canonical_name=None, log_entry=entry)

    decision = thresholds.decide(match.score)
    canonical = match.canonical_name if decision == ResolutionDecision.AUTOMATIC else None
    entry = EntityMappingLogEntry(
        raw_name=raw_name, canonical_name=match.canonical_name if decision != ResolutionDecision.UNRESOLVED else None,
        method="fuzzy", confidence=match.score, decision=decision, timestamp=now,
    )
    return ResolutionResult(canonical_name=canonical, log_entry=entry)
