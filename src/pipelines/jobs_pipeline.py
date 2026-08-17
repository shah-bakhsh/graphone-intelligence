"""Jobs pipeline: crawl -> date/freshness -> dedup -> entity resolution -> store."""
from __future__ import annotations

import logging
from typing import Any

from dateutil import parser as dateutil_parser
from pydantic import ValidationError

from src.deduplication.deduplicator import Deduplicator
from src.pipelines.freshness_pipeline import evaluate_freshness
from src.resolution.aliases import AliasRegistry
from src.resolution.resolver import resolve_entity
from src.schemas.common import DateSource
from src.schemas.job import JobContent, JobRecord
from src.storage.database import get_session
from src.storage.repositories import EntityMappingRepository, JobRepository, ProcessingErrorRepository
from src.utils.hashing import fingerprint as compute_fingerprint
from src.utils.time import to_utc, utcnow

logger = logging.getLogger("graphone.pipelines.jobs")


async def process_job_record(
    raw: dict[str, Any], source_name: str, dedup: Deduplicator, registry: AliasRegistry, metrics,
    freshness_hours: int = 24, require_fresh: bool = False,
) -> JobRecord | None:
    metrics.increment("records_extracted")

    fp = compute_fingerprint(raw["url"], raw.get("role", ""), raw.get("published_date"))
    if not await dedup.claim(fp):
        metrics.increment("duplicates")
        return None

    published_date = None
    if raw.get("published_date"):
        try:
            published_date = to_utc(dateutil_parser.parse(raw["published_date"]))
        except (ValueError, OverflowError, TypeError):
            published_date = None

    date_source = DateSource(raw.get("date_source", "UNKNOWN"))
    freshness = evaluate_freshness(published_date, date_source, window_hours=freshness_hours)

    if freshness.freshness_status.value == "FRESH":
        metrics.increment("fresh_records")
    elif freshness.freshness_status.value == "STALE":
        metrics.increment("stale_records")

    if require_fresh and freshness.freshness_status.value != "FRESH":
        return None  # spec: only accept jobs confidently within the freshness window

    resolution = resolve_entity(raw["company"], registry)
    async with get_session() as session:
        await EntityMappingRepository().insert(session, resolution.log_entry)
        await session.commit()

    try:
        content = JobContent(
            company=raw["company"],
            canonicalCompany=resolution.canonical_name,
            role=raw["role"],
            url=raw["url"],
            remote=raw.get("remote"),
            roleFamily=raw.get("roleFamily"),
            published_date=freshness.published_at,
            date_source=date_source,
            freshness_status=freshness.freshness_status,
        )
        return JobRecord(
            source={"name": source_name, "url": raw["url"]},
            collectedAt=utcnow(), fingerprint=fp, content=content,
        )
    except ValidationError as exc:
        metrics.increment("schema_validation_failures")
        async with get_session() as session:
            await ProcessingErrorRepository().log(session, "job_validation", str(exc), source_name, raw.get("url"))
            await session.commit()
        return None


async def store_job_record(record: JobRecord) -> None:
    async with get_session() as session:
        await JobRepository().upsert(session, record.fingerprint, record.model_dump(mode="json"))
        await session.commit()
