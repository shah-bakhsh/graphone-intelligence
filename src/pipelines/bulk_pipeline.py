"""Generic bulk-acquisition orchestrator.

Wires a BaseCrawler subclass through discover -> fetch -> parse and hands
each raw record to a pipeline-specific processor callback. This keeps the
crawler business logic reusable across scales - the same code path runs a
100-record demo or a 100k-record production run; only concurrency and
`limit` change (spec section 25: "crawler business logic must not need to
be rewritten").
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable

from src.crawlers.base import BaseCrawler
from src.observability.metrics import MetricsRegistry

logger = logging.getLogger("graphone.pipelines.bulk")

RecordProcessor = Callable[[dict[str, Any]], Awaitable[Any]]


async def run_crawler_pipeline(
    crawler: BaseCrawler,
    processor: RecordProcessor,
    metrics: MetricsRegistry,
    limit: int | None = None,
    max_concurrent_processing: int = 10,
) -> list[Any]:
    """Run a crawler end-to-end, processing yielded raw records concurrently
    (bounded) through `processor`, and return the list of successfully
    processed (non-None) results."""
    semaphore = asyncio.Semaphore(max_concurrent_processing)
    results: list[Any] = []

    async def _process_one(raw: dict[str, Any]):
        async with semaphore:
            try:
                result = await processor(raw)
            except Exception as exc:  # noqa: BLE001 - one bad record must not kill the run
                logger.error("processor failed source=%s error=%s", crawler.source_name, exc)
                metrics.increment("fetch_failure")
                return None
            if result is not None:
                results.append(result)
            return result

    tasks = []
    async for raw in crawler.run(limit=limit):
        metrics.increment("urls_fetched")
        tasks.append(asyncio.create_task(_process_one(raw)))

    if tasks:
        await asyncio.gather(*tasks)

    metrics.increment("fetch_success", len(results))
    return results
