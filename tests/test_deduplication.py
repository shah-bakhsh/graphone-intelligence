"""Tests for fingerprinting and the claim-based deduplicator."""
from __future__ import annotations

import pytest

from src.deduplication.deduplicator import Deduplicator, InMemoryDedupStore
from src.utils.hashing import fingerprint, normalize_title, normalize_url


def test_normalize_url_strips_tracking_params():
    a = normalize_url("https://example.com/article?utm_source=twitter&id=5")
    b = normalize_url("https://example.com/article?id=5")
    assert a == b


def test_normalize_url_strips_trailing_slash_and_case():
    a = normalize_url("HTTPS://Example.com/Path/")
    b = normalize_url("https://example.com/Path")
    assert a == b


def test_normalize_title_strips_punctuation_and_case():
    assert normalize_title("Hello, World!!") == normalize_title("hello world")


def test_fingerprint_same_url_different_representations():
    fp1 = fingerprint("https://example.com/a?utm_source=x", "Title", "2026-08-14")
    fp2 = fingerprint("https://example.com/a/", "Title!!", "2026-08-14T10:00:00Z")
    assert fp1 == fp2


def test_fingerprint_different_content_differs():
    fp1 = fingerprint("https://example.com/a", "Title A", "2026-08-14")
    fp2 = fingerprint("https://example.com/b", "Title B", "2026-08-15")
    assert fp1 != fp2


@pytest.mark.asyncio
async def test_deduplicator_claims_once():
    dedup = Deduplicator(InMemoryDedupStore())
    fp = "abc123"
    first = await dedup.claim(fp)
    second = await dedup.claim(fp)
    assert first is True
    assert second is False
    assert dedup.duplicate_count == 1


@pytest.mark.asyncio
async def test_deduplicator_distinct_fingerprints_both_claimed():
    dedup = Deduplicator(InMemoryDedupStore())
    assert await dedup.claim("fp1") is True
    assert await dedup.claim("fp2") is True
    assert dedup.duplicate_count == 0
