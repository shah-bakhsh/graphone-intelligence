"""Repository layer: upsert-on-fingerprint persistence for each record type.

Using fingerprint as the natural unique key means re-running a pipeline is
safe (idempotent) - a record already seen is updated in place rather than
duplicated, which also supports the deduplication requirement at the
storage layer as a second line of defense behind the Redis-based claim().
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.storage.models import (
    EntityMappingModel,
    JobModel,
    NewsModel,
    ProcessingErrorModel,
    ProductModel,
    ResearchPaperModel,
    StartupModel,
)
from src.utils.time import to_utc, utcnow

logger = logging.getLogger("graphone.storage.repositories")


def _parse_dt(value: Any) -> Any:
    """Coerce an ISO-8601 string (as produced by Pydantic's model_dump(mode='json'))
    back into a timezone-aware datetime for DateTime columns. Passes through
    None and already-datetime values unchanged."""
    if value is None or isinstance(value, datetime):
        return to_utc(value) if isinstance(value, datetime) else value
    if isinstance(value, str):
        from dateutil import parser as dateutil_parser
        return to_utc(dateutil_parser.parse(value))
    return value


async def _upsert(session: AsyncSession, model_cls, fingerprint: str, values: dict[str, Any]):
    existing = (await session.execute(select(model_cls).where(model_cls.fingerprint == fingerprint))).scalar_one_or_none()
    if existing:
        for key, value in values.items():
            setattr(existing, key, value)
        return existing
    instance = model_cls(fingerprint=fingerprint, **values)
    session.add(instance)
    return instance


class StartupRepository:
    async def upsert(self, session: AsyncSession, fingerprint: str, record: dict[str, Any]) -> StartupModel:
        content = record["content"]
        return await _upsert(session, StartupModel, fingerprint, {
            "entity_name": content["entityName"],
            "canonical_entity_name": content.get("canonicalEntityName"),
            "employee_count": content.get("data", {}).get("employeeCount"),
            "source_name": record["source"]["name"],
            "source_url": record["source"]["url"],
            "collected_at": _parse_dt(record["collectedAt"]),
            "payload": record,
        })


class ProductRepository:
    async def upsert(self, session: AsyncSession, fingerprint: str, record: dict[str, Any]) -> ProductModel:
        content = record["content"]
        return await _upsert(session, ProductModel, fingerprint, {
            "startup_name": content["startupName"],
            "canonical_startup_name": content.get("canonicalStartupName"),
            "pricing_model": content.get("pricingModel"),
            "source_name": record["source"]["name"],
            "source_url": record["source"]["url"],
            "collected_at": _parse_dt(record["collectedAt"]),
            "payload": record,
        })


class ResearchRepository:
    async def upsert(self, session: AsyncSession, fingerprint: str, record: dict[str, Any]) -> ResearchPaperModel:
        content = record["content"]
        return await _upsert(session, ResearchPaperModel, fingerprint, {
            "title": content["title"],
            "paper_url": content["paper_url"],
            "github_url": content.get("github_url"),
            "github_stars": content.get("github_stars"),
            "published_date": _parse_dt(content.get("published_date")),
            "source_name": record["source"]["name"],
            "source_url": record["source"]["url"],
            "collected_at": _parse_dt(record["collectedAt"]),
            "payload": record,
        })


class JobRepository:
    async def upsert(self, session: AsyncSession, fingerprint: str, record: dict[str, Any]) -> JobModel:
        content = record["content"]
        return await _upsert(session, JobModel, fingerprint, {
            "company": content["company"],
            "canonical_company": content.get("canonicalCompany"),
            "role": content["role"],
            "url": content["url"],
            "published_date": _parse_dt(content.get("published_date")),
            "freshness_status": content.get("freshness_status", "UNKNOWN"),
            "source_name": record["source"]["name"],
            "collected_at": _parse_dt(record["collectedAt"]),
            "payload": record,
        })


class NewsRepository:
    async def upsert(self, session: AsyncSession, fingerprint: str, record: dict[str, Any]) -> NewsModel:
        content = record["content"]
        return await _upsert(session, NewsModel, fingerprint, {
            "title": content["title"],
            "url": content["url"],
            "published_date": _parse_dt(content.get("published_date")),
            "freshness_status": content.get("freshness_status", "UNKNOWN"),
            "source_name": record["source"]["name"],
            "collected_at": _parse_dt(record["collectedAt"]),
            "payload": record,
        })


class EntityMappingRepository:
    async def insert(self, session: AsyncSession, entry) -> EntityMappingModel:
        instance = EntityMappingModel(
            raw_name=entry.raw_name,
            canonical_name=entry.canonical_name,
            method=entry.method,
            confidence=entry.confidence,
            decision=entry.decision.value if hasattr(entry.decision, "value") else str(entry.decision),
            timestamp=entry.timestamp,
        )
        session.add(instance)
        return instance


class ProcessingErrorRepository:
    async def log(self, session: AsyncSession, stage: str, error: str, source_name: str | None = None, identifier: str | None = None):
        instance = ProcessingErrorModel(
            stage=stage, source_name=source_name, identifier=identifier,
            error=error[:2000], created_at=utcnow(),
        )
        session.add(instance)
        return instance
