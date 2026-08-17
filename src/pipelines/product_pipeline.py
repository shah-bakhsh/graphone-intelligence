"""Product pipeline: crawl -> validate -> dedup -> entity resolution -> store."""
from __future__ import annotations

import logging
from typing import Any

from pydantic import ValidationError

from src.deduplication.deduplicator import Deduplicator
from src.resolution.aliases import AliasRegistry
from src.resolution.resolver import resolve_entity
from src.schemas.product import ProductContent, ProductRecord
from src.storage.database import get_session
from src.storage.repositories import EntityMappingRepository, ProcessingErrorRepository, ProductRepository
from src.utils.hashing import fingerprint as compute_fingerprint
from src.utils.time import utcnow

logger = logging.getLogger("graphone.pipelines.product")


async def process_product_record(
    raw: dict[str, Any], source_name: str, dedup: Deduplicator, registry: AliasRegistry, metrics,
) -> ProductRecord | None:
    metrics.increment("records_extracted")

    fp = compute_fingerprint(raw.get("source_url", ""), raw.get("productName") or raw.get("startupName", ""))
    if not await dedup.claim(fp):
        metrics.increment("duplicates")
        return None

    resolution = resolve_entity(raw["startupName"], registry)
    async with get_session() as session:
        await EntityMappingRepository().insert(session, resolution.log_entry)
        await session.commit()

    try:
        content = ProductContent(
            startupName=raw["startupName"],
            canonicalStartupName=resolution.canonical_name,
            productName=raw.get("productName"),
            pricingModel=raw.get("pricingModel"),
            tagline=raw.get("tagline"),
            url=raw.get("url"),
        )
        return ProductRecord(
            source={"name": source_name, "url": raw.get("source_url") or raw.get("url", "")},
            collectedAt=utcnow(), fingerprint=fp, content=content,
        )
    except ValidationError as exc:
        metrics.increment("schema_validation_failures")
        async with get_session() as session:
            await ProcessingErrorRepository().log(session, "product_validation", str(exc), source_name, raw.get("url"))
            await session.commit()
        return None


async def store_product_record(record: ProductRecord) -> None:
    async with get_session() as session:
        await ProductRepository().upsert(session, record.fingerprint, record.model_dump(mode="json"))
        await session.commit()
