"""Integration-style tests for the record-processing pipelines against an
in-memory SQLite database and in-memory dedup store."""
from __future__ import annotations

import pytest

from src.deduplication.deduplicator import Deduplicator, InMemoryDedupStore
from src.observability.metrics import MetricsRegistry
from src.pipelines.jobs_pipeline import process_job_record
from src.pipelines.news_pipeline import process_news_record
from src.pipelines.product_pipeline import process_product_record
from src.pipelines.startup_pipeline import process_startup_record
from src.resolution.aliases import load_alias_registry
from src.storage.database import init_db
from src.utils.time import utcnow


@pytest.fixture(autouse=True)
async def _init_database():
    await init_db()
    yield


@pytest.mark.asyncio
async def test_startup_pipeline_produces_valid_record():
    dedup = Deduplicator(InMemoryDedupStore())
    registry = load_alias_registry()
    metrics = MetricsRegistry()

    raw = {"entityName": "OpenAI", "website": "https://openai.com", "employeeCount": None,
           "source_url": "https://www.ycombinator.com/companies/openai"}
    record = await process_startup_record(raw, "ycombinator_companies", dedup, registry, metrics)

    assert record is not None
    assert record.content.entityName == "OpenAI"
    assert record.content.canonicalEntityName == "OpenAI"
    assert record.fingerprint is not None


@pytest.mark.asyncio
async def test_startup_pipeline_deduplicates_repeated_input():
    dedup = Deduplicator(InMemoryDedupStore())
    registry = load_alias_registry()
    metrics = MetricsRegistry()

    raw = {"entityName": "Anthropic AI", "website": "https://anthropic.com", "employeeCount": None,
           "source_url": "https://www.ycombinator.com/companies/anthropic"}

    first = await process_startup_record(raw, "ycombinator_companies", dedup, registry, metrics)
    second = await process_startup_record(raw, "ycombinator_companies", dedup, registry, metrics)

    assert first is not None
    assert second is None  # second call is a duplicate
    assert metrics.get("duplicates") == 1


@pytest.mark.asyncio
async def test_product_pipeline_never_guesses_pricing():
    dedup = Deduplicator(InMemoryDedupStore())
    registry = load_alias_registry()
    metrics = MetricsRegistry()

    raw = {"startupName": "Mystery Co", "productName": "Mystery Tool",
           "url": "https://example.com/mystery", "pricingModel": None,
           "source_url": "https://producthunt.com/posts/mystery"}
    record = await process_product_record(raw, "producthunt", dedup, registry, metrics)

    assert record is not None
    assert record.content.pricingModel is None


@pytest.mark.asyncio
async def test_news_pipeline_marks_fresh_article_correctly():
    dedup = Deduplicator(InMemoryDedupStore())
    metrics = MetricsRegistry()

    raw = {"title": "Breaking AI News", "url": "https://example.com/breaking-news",
           "summary": "summary", "full_text": "full text",
           "published_date": utcnow().isoformat(), "date_source": "JSON_LD",
           "source_url": "https://example.com/breaking-news"}
    record = await process_news_record(raw, "test_feed", dedup, metrics, freshness_hours=24)

    assert record is not None
    assert record.content.freshness_status.value == "FRESH"
    assert metrics.get("fresh_records") == 1


@pytest.mark.asyncio
async def test_jobs_pipeline_require_fresh_filters_stale():
    from datetime import timedelta
    dedup = Deduplicator(InMemoryDedupStore())
    registry = load_alias_registry()
    metrics = MetricsRegistry()

    stale_date = (utcnow() - timedelta(days=5)).isoformat()
    raw = {"company": "TestCo", "role": "ML Engineer", "url": "https://example.com/job1",
           "remote": True, "roleFamily": "AI/ML", "published_date": stale_date, "date_source": "API_FIELD"}

    record = await process_job_record(raw, "test_board", dedup, registry, metrics,
                                       freshness_hours=24, require_fresh=True)
    assert record is None  # filtered out because stale and require_fresh=True


@pytest.mark.asyncio
async def test_jobs_pipeline_allows_stale_when_not_required_fresh():
    from datetime import timedelta
    dedup = Deduplicator(InMemoryDedupStore())
    registry = load_alias_registry()
    metrics = MetricsRegistry()

    stale_date = (utcnow() - timedelta(days=5)).isoformat()
    raw = {"company": "TestCo", "role": "ML Engineer", "url": "https://example.com/job2",
           "remote": True, "roleFamily": "AI/ML", "published_date": stale_date, "date_source": "API_FIELD"}

    record = await process_job_record(raw, "test_board", dedup, registry, metrics,
                                       freshness_hours=24, require_fresh=False)
    assert record is not None
    assert record.content.freshness_status.value == "STALE"
