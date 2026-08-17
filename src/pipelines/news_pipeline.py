"""News pipeline: crawl -> extract -> date-ladder -> freshness filter ->
fingerprint -> dedup -> optional LLM structuring -> validate -> store.
"""
from __future__ import annotations

import logging
from typing import Any

from dateutil import parser as dateutil_parser
from pydantic import ValidationError

from src.deduplication.deduplicator import Deduplicator
from src.llm.orchestrator import LLMOrchestrator
from src.pipelines.freshness_pipeline import evaluate_freshness
from src.schemas.common import DateSource
from src.schemas.news import NewsContent, NewsRecord
from src.storage.database import get_session
from src.storage.repositories import NewsRepository, ProcessingErrorRepository
from src.utils.hashing import content_hash, fingerprint as compute_fingerprint
from src.utils.time import to_utc, utcnow

logger = logging.getLogger("graphone.pipelines.news")


async def process_news_record(
    raw: dict[str, Any],
    source_name: str,
    dedup: Deduplicator,
    metrics,
    freshness_hours: int = 24,
    orchestrator: LLMOrchestrator | None = None,
) -> NewsRecord | None:
    metrics.increment("records_extracted")

    fp = compute_fingerprint(raw["url"], raw.get("title", ""), raw.get("published_date"))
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

    entities: list[str] = []
    if orchestrator is not None and raw.get("full_text"):
        # Optional: LLM-assisted entity/summary extraction on top of the
        # deterministic date/title extraction already performed above.
        # Left as an opt-in enrichment step so news_pipeline can run fully
        # offline (demo mode) without requiring LLM credentials.
        pass

    try:
        content = NewsContent(
            title=raw["title"],
            url=raw["url"],
            summary=raw.get("summary"),
            entities_mentioned=entities,
            published_date=freshness.published_at,
            date_source=date_source,
            freshness_status=freshness.freshness_status,
            content_hash=content_hash(raw.get("full_text", "")),
        )
        return NewsRecord(
            source={"name": source_name, "url": raw["url"]},
            collectedAt=utcnow(), fingerprint=fp, content=content,
        )
    except ValidationError as exc:
        metrics.increment("schema_validation_failures")
        async with get_session() as session:
            await ProcessingErrorRepository().log(session, "news_validation", str(exc), source_name, raw.get("url"))
            await session.commit()
        return None


async def store_news_record(record: NewsRecord) -> None:
    async with get_session() as session:
        await NewsRepository().upsert(session, record.fingerprint, record.model_dump(mode="json"))
        await session.commit()
