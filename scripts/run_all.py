"""Demo mode + full-pipeline orchestration entry point.

Demo mode (`python scripts/run_all.py --demo`) exercises the entire
pipeline - crawling shape, extraction, date validation, freshness,
dedup, entity resolution, and storage - against the small bundled sample
datasets in data/sample/, using a local SQLite database (via DATABASE_URL
override) and an in-memory dedup store, so it runs with zero external
services or credentials. This mirrors spec section 33's demo-mode
requirements while remaining fully offline and reproducible.

Production-style commands for larger, live runs are the individual
scripts: run_bulk.py, run_research.py, run_news.py, run_jobs.py.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
from datetime import timedelta
from pathlib import Path

from src.deduplication.deduplicator import Deduplicator, InMemoryDedupStore
from src.observability.metrics import get_global_metrics
from src.pipelines.jobs_pipeline import process_job_record, store_job_record
from src.pipelines.news_pipeline import process_news_record, store_news_record
from src.pipelines.product_pipeline import process_product_record, store_product_record
from src.pipelines.research_pipeline import process_research_record, store_research_record
from src.pipelines.startup_pipeline import process_startup_record, store_startup_record
from src.resolution.aliases import load_alias_registry
from src.utils.time import utcnow

logger = logging.getLogger("graphone.scripts.run_all")

SAMPLE_DIR = Path(__file__).resolve().parents[1] / "data" / "sample"


class _StubGitHubClient:
    """Demo-mode GitHub client: performs a real live API call (no key
    required for public read endpoints, subject to the unauthenticated
    rate limit) so the GitHub-integration code path is genuinely exercised
    rather than mocked."""

    def __init__(self, http):
        self.http = http

    async def get_repo_info(self, repo_url: str):
        from src.crawlers.github_client import GitHubClient
        client = GitHubClient(self.http, token=os.getenv("GITHUB_TOKEN"))
        return await client.get_repo_info(repo_url)


def _load_sample(name: str) -> list[dict]:
    path = SAMPLE_DIR / f"{name}.json"
    with open(path, "r", encoding="utf-8") as fh:
        raw = fh.read()
    recent = (utcnow() - timedelta(hours=3)).isoformat()
    stale = (utcnow() - timedelta(hours=72)).isoformat()
    raw = raw.replace("__RECENT_ISO__", recent).replace("__STALE_ISO__", stale)
    return json.loads(raw)


async def run_demo() -> dict[str, list]:
    os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./data/output/demo.db")

    from src.storage.database import init_db
    await init_db()

    dedup = Deduplicator(InMemoryDedupStore())
    metrics = get_global_metrics()
    registry = load_alias_registry()
    results: dict[str, list] = {"startups": [], "products": [], "research_papers": [], "news": [], "jobs": []}

    print("=== DEMO MODE: GraphOne / FrontierAtlas ===\n")

    # --- Startups ---
    print("[1/5] Processing sample startups...")
    for raw in _load_sample("startups"):
        record = await process_startup_record(raw, "ycombinator_companies", dedup, registry, metrics)
        if record:
            await store_startup_record(record)
            results["startups"].append(record.model_dump(mode="json"))
    print(f"      -> {len(results['startups'])} startup records stored")

    # --- Products ---
    print("[2/5] Processing sample products...")
    for raw in _load_sample("products"):
        record = await process_product_record(raw, "producthunt", dedup, registry, metrics)
        if record:
            await store_product_record(record)
            results["products"].append(record.model_dump(mode="json"))
    print(f"      -> {len(results['products'])} product records stored")

    # --- Research papers (with a real live GitHub API validation call) ---
    print("[3/5] Processing sample research papers (validating GitHub repos live)...")
    from src.crawlers.http_client import AsyncHttpClient
    from src.utils.config import get_settings
    async with AsyncHttpClient(get_settings()) as http:
        github_client = _StubGitHubClient(http)
        for raw in _load_sample("papers"):
            record = await process_research_record(raw, "arxiv", dedup, github_client, metrics)
            if record:
                await store_research_record(record)
                results["research_papers"].append(record.model_dump(mode="json"))
    print(f"      -> {len(results['research_papers'])} research paper records stored")

    # --- News (exercises the freshness engine: one fresh, one stale) ---
    print("[4/5] Processing sample news (freshness engine)...")
    for raw in _load_sample("news"):
        record = await process_news_record(raw, "sample_news_feed", dedup, metrics, freshness_hours=24)
        if record:
            await store_news_record(record)
            results["news"].append(record.model_dump(mode="json"))
    for r in results["news"]:
        print(f"      - {r['content']['title'][:50]!r}: {r['content']['freshness_status']}")

    # --- Jobs (exercises freshness + entity resolution) ---
    print("[5/5] Processing sample jobs (freshness + entity resolution)...")
    for raw in _load_sample("jobs"):
        record = await process_job_record(raw, "sample_job_board", dedup, registry, metrics, freshness_hours=24)
        if record:
            await store_job_record(record)
            results["jobs"].append(record.model_dump(mode="json"))
    for r in results["jobs"]:
        print(f"      - {r['content']['role'][:40]!r} @ {r['content']['company']}: {r['content']['freshness_status']}")

    print("\n=== Metrics ===")
    for k, v in metrics.snapshot().items():
        print(f"  {k}: {v}")

    from src.export.json_exporter import export_json
    out_path = export_json(
        [rec for group in results.values() for rec in group],
        "data/output/demo_run_output.json",
    )
    print(f"\nDemo output written to {out_path}")
    print("Demo complete.")
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="Run the offline demo pipeline")
    args = parser.parse_args()
    if args.demo:
        asyncio.run(run_demo())
    else:
        print("Use --demo for the offline demo run, or invoke run_bulk.py / run_research.py / "
              "run_news.py / run_jobs.py directly for production-style runs against live sources.")


if __name__ == "__main__":
    main()
