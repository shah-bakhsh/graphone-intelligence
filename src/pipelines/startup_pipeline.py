"""Startup pipeline: crawl -> validate -> dedup -> entity resolution -> store."""
from __future__ import annotations

import logging
from typing import Any

from pydantic import ValidationError

from src.deduplication.deduplicator import Deduplicator
from src.resolution.aliases import AliasRegistry
from src.resolution.resolver import resolve_entity
from src.schemas.startup import StartupContent, StartupData, StartupRecord
from src.storage.database import get_session
from src.storage.repositories import EntityMappingRepository, ProcessingErrorRepository, StartupRepository
from src.utils.hashing import fingerprint as compute_fingerprint
from src.utils.time import utcnow

logger = logging.getLogger("graphone.pipelines.startup")


async def process_startup_record(
    raw: dict[str, Any], source_name: str, dedup: Deduplicator, registry: AliasRegistry, metrics,
) -> StartupRecord | None:
    metrics.increment("records_extracted")

    fp = compute_fingerprint(raw["source_url"], raw.get("entityName", ""))
    if not await dedup.claim(fp):
        metrics.increment("duplicates")
        return None

    resolution = resolve_entity(raw["entityName"], registry)
    async with get_session() as session:
        await EntityMappingRepository().insert(session, resolution.log_entry)
        await session.commit()

    try:
        content = StartupContent(
            entityName=raw["entityName"],
            canonicalEntityName=resolution.canonical_name,
            data=StartupData(
                employeeCount=raw.get("employeeCount"),
                batch=raw.get("batch"),
                tags=raw.get("tags", []),
                website=raw.get("website"),
            ),
        )
        return StartupRecord(
            source={"name": source_name, "url": raw["source_url"]},
            collectedAt=utcnow(), fingerprint=fp, content=content,
        )
    except ValidationError as exc:
        metrics.increment("schema_validation_failures")
        async with get_session() as session:
            await ProcessingErrorRepository().log(session, "startup_validation", str(exc), source_name, raw.get("source_url"))
            await session.commit()
        return None


async def store_startup_record(record: StartupRecord) -> None:
    async with get_session() as session:
        await StartupRepository().upsert(session, record.fingerprint, record.model_dump(mode="json"))
        await session.commit()
