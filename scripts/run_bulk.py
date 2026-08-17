"""Runs the startup + product bulk-acquisition pipelines together."""
from __future__ import annotations

import asyncio
import logging

from src.crawlers.http_client import AsyncHttpClient
from src.crawlers.product_crawler import GitHubTrendingProductCrawler, ProductCrawler
from src.crawlers.startup_crawler import GitHubAIStartupCrawler, StartupCrawler
from src.deduplication.deduplicator import Deduplicator
from src.observability.metrics import get_global_metrics
from src.pipelines.bulk_pipeline import run_crawler_pipeline
from src.pipelines.product_pipeline import process_product_record, store_product_record
from src.pipelines.startup_pipeline import process_startup_record, store_startup_record
from src.resolution.aliases import load_alias_registry
from src.storage.database import init_db
from src.storage.redis import get_redis_or_fallback
from src.utils.config import get_settings

logger = logging.getLogger("graphone.scripts.bulk")


async def main(limit: int | None = None) -> dict[str, list]:
    settings = get_settings()
    await init_db()
    redis_client = await get_redis_or_fallback(settings)
    dedup = Deduplicator(redis_client)
    metrics = get_global_metrics()
    registry = load_alias_registry()

    results = {"startups": [], "products": []}
    async with AsyncHttpClient(settings) as http:
        startup_crawlers = [
            GitHubAIStartupCrawler(http, target_count=limit or 1200, github_token=settings.github_token),
            StartupCrawler(http, target_count=limit or 1000),
        ]
        for crawler in startup_crawlers:
            try:
                async def startup_processor(raw, _source_name=crawler.source_name):
                    record = await process_startup_record(raw, _source_name, dedup, registry, metrics)
                    if record:
                        await store_startup_record(record)
                    return record

                res = await run_crawler_pipeline(crawler, startup_processor, metrics, limit=limit)
                results["startups"].extend(res)
            except Exception as exc:
                logger.error("error running %s: %s", crawler.source_name, exc)

        product_crawlers = [
            GitHubTrendingProductCrawler(http, target_count=limit or 1200, github_token=settings.github_token),
            ProductCrawler(http, target_count=limit or 1000),
        ]
        for crawler in product_crawlers:
            try:
                async def product_processor(raw, _source_name=crawler.source_name):
                    record = await process_product_record(raw, _source_name, dedup, registry, metrics)
                    if record:
                        await store_product_record(record)
                    return record

                res = await run_crawler_pipeline(crawler, product_processor, metrics, limit=limit)
                results["products"].extend(res)
            except Exception as exc:
                logger.error("error running %s: %s", crawler.source_name, exc)

    logger.info("bulk pipeline complete: %s startups, %s products, metrics=%s",
                len(results["startups"]), len(results["products"]), metrics.snapshot())
    return results


if __name__ == "__main__":
    asyncio.run(main())
