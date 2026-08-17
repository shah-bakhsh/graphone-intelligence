"""Runs the news pipeline across all 5 configured AI news RSS sources."""
from __future__ import annotations

import asyncio
import logging

from src.crawlers.http_client import AsyncHttpClient
from src.crawlers.news_crawler import NEWS_FEEDS, NewsCrawler
from src.deduplication.deduplicator import Deduplicator
from src.observability.metrics import get_global_metrics
from src.pipelines.bulk_pipeline import run_crawler_pipeline
from src.pipelines.news_pipeline import process_news_record, store_news_record
from src.storage.database import init_db
from src.storage.redis import get_redis_or_fallback
from src.utils.config import get_settings

logger = logging.getLogger("graphone.scripts.news")


async def main(limit: int | None = None) -> list:
    settings = get_settings()
    await init_db()
    redis_client = await get_redis_or_fallback(settings)
    dedup = Deduplicator(redis_client)
    metrics = get_global_metrics()

    all_records = []
    async with AsyncHttpClient(settings) as http:
        for feed_name, feed_url in NEWS_FEEDS.items():
            try:
                crawler = NewsCrawler(http, feed_name, feed_url)

                async def processor(raw, _feed_name=feed_name):
                    record = await process_news_record(raw, _feed_name, dedup, metrics, settings.freshness_hours)
                    if record:
                        await store_news_record(record)
                    return record

                results = await run_crawler_pipeline(crawler, processor, metrics, limit=limit)
                all_records.extend(results)
            except Exception as exc:
                logger.error("error processing feed %s: %s", feed_name, exc)

    logger.info("news pipeline complete: %s records, metrics=%s", len(all_records), metrics.snapshot())
    return all_records


if __name__ == "__main__":
    asyncio.run(main())
