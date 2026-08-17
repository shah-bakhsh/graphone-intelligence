"""Runs the jobs pipeline across all 5 configured AI job board sources."""
from __future__ import annotations

import asyncio
import logging

from src.crawlers.http_client import AsyncHttpClient
from src.crawlers.jobs_crawler import (
    GitHubHiringIssuesJobsCrawler,
    HNWhosHiringJobsCrawler,
    RemoteOkJobsCrawler,
    WellfoundJobsCrawler,
    WorkingNomadsJobsCrawler,
)
from src.deduplication.deduplicator import Deduplicator
from src.observability.metrics import get_global_metrics
from src.pipelines.bulk_pipeline import run_crawler_pipeline
from src.pipelines.jobs_pipeline import process_job_record, store_job_record
from src.resolution.aliases import load_alias_registry
from src.storage.database import init_db
from src.storage.redis import get_redis_or_fallback
from src.utils.config import get_settings

logger = logging.getLogger("graphone.scripts.jobs")


async def main(limit: int | None = None) -> list:
    settings = get_settings()
    await init_db()
    redis_client = await get_redis_or_fallback(settings)
    dedup = Deduplicator(redis_client)
    metrics = get_global_metrics()
    registry = load_alias_registry()

    all_records = []
    async with AsyncHttpClient(settings) as http:
        crawlers = [
            RemoteOkJobsCrawler(http),
            WorkingNomadsJobsCrawler(http),
            HNWhosHiringJobsCrawler(http),
            WellfoundJobsCrawler(http),
            GitHubHiringIssuesJobsCrawler(http, github_token=settings.github_token),
        ]
        for crawler in crawlers:
            async def processor(raw, _source_name=crawler.source_name):
                record = await process_job_record(raw, _source_name, dedup, registry, metrics, settings.freshness_hours)
                if record:
                    await store_job_record(record)
                return record

            results = await run_crawler_pipeline(crawler, processor, metrics, limit=limit)
            all_records.extend(results)

    logger.info("jobs pipeline complete: %s records, metrics=%s", len(all_records), metrics.snapshot())
    return all_records


if __name__ == "__main__":
    asyncio.run(main())
