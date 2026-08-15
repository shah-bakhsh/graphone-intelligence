"""Shared Pydantic base types used across all record schemas.

These models are the enforcement layer for the anti-hallucination rule: any
field that cannot be verified from source data MUST be null, never guessed.
Pydantic's strict validation rejects malformed LLM output before it can
reach storage or export.
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RecordType(str, Enum):
    STARTUP = "STARTUP"
    PRODUCT = "PRODUCT"
    RESEARCH_PAPER = "RESEARCH_PAPER"
    JOB = "JOB"
    NEWS = "NEWS"


class FreshnessStatus(str, Enum):
    FRESH = "FRESH"
    STALE = "STALE"
    UNKNOWN = "UNKNOWN"  # no reliable date could be established


class DateSource(str, Enum):
    JSON_LD = "JSON_LD"
    META_TAG = "META_TAG"
    OPENGRAPH = "OPENGRAPH"
    TIME_TAG = "TIME_TAG"
    VISIBLE_TEXT = "VISIBLE_TEXT"
    RELATIVE_TEXT = "RELATIVE_TEXT"
    SOURCE_HEURISTIC = "SOURCE_HEURISTIC"
    LAST_SEEN_HEURISTIC = "LAST_SEEN_HEURISTIC"
    API_FIELD = "API_FIELD"
    UNKNOWN = "UNKNOWN"


class SourceRef(BaseModel):
    """Provenance for a single record - required on every output record."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, description="Registered source name from sources.yaml")
    url: str = Field(..., min_length=1, description="Canonical URL the record was collected from")

    @field_validator("url")
    @classmethod
    def url_must_look_valid(cls, v: str) -> str:
        if not (v.startswith("http://") or v.startswith("https://")):
            raise ValueError(f"source.url must be an absolute http(s) URL, got: {v!r}")
        return v


class BaseRecord(BaseModel):
    """Common envelope fields shared by every record type."""

    model_config = ConfigDict(extra="forbid")

    schemaVersion: str = Field(default="1.0")
    recordType: RecordType
    source: SourceRef
    collectedAt: datetime
    fingerprint: Optional[str] = Field(default=None, description="Deduplication fingerprint, set by pipeline")

    @field_validator("collectedAt")
    @classmethod
    def collected_at_must_be_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("collectedAt must be timezone-aware UTC")
        return v
