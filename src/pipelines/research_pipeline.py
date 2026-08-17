"""Research paper pipeline: crawl -> validate -> dedup -> GitHub enrichment
-> store. LLM structuring is optional here since arXiv/PapersWithCode
already return structured fields; the orchestrator is used only when a
source returns free text needing extraction (documented extension point).
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from dateutil import parser as dateutil_parser
from pydantic import ValidationError

from src.crawlers.github_client import GitHubClient
from src.deduplication.deduplicator import Deduplicator
from src.schemas.research import ResearchContent, ResearchRecord
from src.storage.database import get_session
from src.storage.repositories import ProcessingErrorRepository, ResearchRepository
from src.utils.hashing import fingerprint as compute_fingerprint
from src.utils.time import to_utc, utcnow

logger = logging.getLogger("graphone.pipelines.research")


async def process_research_record(
    raw: dict[str, Any],
    source_name: str,
    dedup: Deduplicator,
    github_client: GitHubClient,
    metrics,
) -> ResearchRecord | None:
    metrics.increment("records_extracted")

    published_date = None
    if raw.get("published_date"):
        try:
            published_date = to_utc(dateutil_parser.parse(raw["published_date"]))
        except (ValueError, OverflowError, TypeError):
            published_date = None

    fp = compute_fingerprint(raw["source_url"], raw.get("title", ""), raw.get("published_date"))
    if not await dedup.claim(fp):
        metrics.increment("duplicates")
        return None

    github_url = None
    github_stars = None
    github_checked_at = None
    for candidate in raw.get("candidate_github_urls", [])[:1]:  # validate first candidate only
        info = await github_client.get_repo_info(candidate)
        if info.exists:
            github_url = info.url
            github_stars = info.stars
            github_checked_at = info.checked_at
        break

    try:
        content = ResearchContent(
            title=raw["title"],
            authors=raw.get("authors", []),
            paper_url=raw["paper_url"],
            github_url=github_url,
            github_stars=github_stars,
            github_checked_at=github_checked_at,
            published_date=published_date,
        )
        record = ResearchRecord(
            source={"name": source_name, "url": raw["source_url"]},
            collectedAt=utcnow(),
            fingerprint=fp,
            content=content,
        )
        return record
    except ValidationError as exc:
        metrics.increment("schema_validation_failures")
        async with get_session() as session:
            await ProcessingErrorRepository().log(session, "research_validation", str(exc), source_name, raw.get("paper_url"))
            await session.commit()
        return None


async def store_research_record(record: ResearchRecord) -> None:
    async with get_session() as session:
        await ResearchRepository().upsert(session, record.fingerprint, record.model_dump(mode="json"))
        await session.commit()
