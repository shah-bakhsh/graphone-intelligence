"""Runs the research paper pipeline (arXiv + PapersWithCode) against live sources."""
from __future__ import annotations

import asyncio
import logging

from src.crawlers.arxiv_crawler import ArxivCrawler
from src.crawlers.github_client import GitHubClient
from src.crawlers.http_client import AsyncHttpClient
from src.crawlers.paperswithcode_crawler import PapersWithCodeCrawler
from src.deduplication.deduplicator import Deduplicator
from src.observability.metrics import get_global_metrics
from src.pipelines.bulk_pipeline import run_crawler_pipeline
from src.pipelines.research_pipeline import process_research_record, store_research_record
from src.storage.database import init_db
from src.storage.redis import get_redis_or_fallback
from src.utils.config import get_settings

logger = logging.getLogger("graphone.scripts.research")


async def main(limit: int | None = None) -> list:
    settings = get_settings()
    await init_db()
    redis_client = await get_redis_or_fallback(settings)
    dedup = Deduplicator(redis_client)
    metrics = get_global_metrics()

    all_records = []
    async with AsyncHttpClient(settings) as http:
        github_client = GitHubClient(http, token=settings.github_token)

        async def processor(raw):
            record = await process_research_record(raw, "arxiv", dedup, github_client, metrics)
            if record:
                await store_research_record(record)
            return record

        for crawler_cls, source_name in [(ArxivCrawler, "arxiv"), (PapersWithCodeCrawler, "paperswithcode")]:
            try:
                crawler = crawler_cls(http, target_count=limit or 1000)

                async def bound_processor(raw, _source_name=source_name):
                    record = await process_research_record(raw, _source_name, dedup, github_client, metrics)
                    if record:
                        await store_research_record(record)
                    return record

                results = await run_crawler_pipeline(crawler, bound_processor, metrics, limit=limit)
                all_records.extend(results)
            except Exception as exc:
                logger.error("error running %s crawler: %s", source_name, exc)

    logger.info("research pipeline complete: %s records, metrics=%s", len(all_records), metrics.snapshot())
    return all_records


if __name__ == "__main__":
    asyncio.run(main())
