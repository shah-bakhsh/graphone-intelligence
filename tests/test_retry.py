"""Tests for generic retry/backoff and LLM 429/413 handling."""
from __future__ import annotations

import pytest

from src.llm.base import LLMPayloadTooLargeError, LLMRateLimitError, LLMResponse
from src.llm.orchestrator import LLMOrchestrator
from src.schemas.startup import StartupContent
from src.utils.retry import RetryExhaustedError, RetryPolicy, retry_async


@pytest.mark.asyncio
async def test_retry_succeeds_after_transient_failures():
    calls = {"count": 0}

    async def flaky():
        calls["count"] += 1
        if calls["count"] < 3:
            raise ValueError("transient")
        return "ok"

    policy = RetryPolicy(max_attempts=5, base_delay_seconds=0.001, max_delay_seconds=0.01, jitter_seconds=0.0)
    result = await retry_async(flaky, policy)
    assert result == "ok"
    assert calls["count"] == 3


@pytest.mark.asyncio
async def test_retry_exhausted_raises():
    async def always_fails():
        raise ValueError("always broken")

    policy = RetryPolicy(max_attempts=3, base_delay_seconds=0.001, max_delay_seconds=0.01, jitter_seconds=0.0)
    with pytest.raises(RetryExhaustedError):
        await retry_async(always_fails, policy)


@pytest.mark.asyncio
async def test_non_retryable_error_stops_immediately():
    calls = {"count": 0}

    async def fails_once():
        calls["count"] += 1
        raise ValueError("not retryable")

    policy = RetryPolicy(max_attempts=5, base_delay_seconds=0.001)
    with pytest.raises(RetryExhaustedError):
        await retry_async(fails_once, policy, is_retryable=lambda e: False)
    assert calls["count"] == 1


class _MockRateLimitedProvider:
    """Provider mock that always raises a 429-equivalent error."""

    name = "mock_rate_limited"
    model = "mock"

    def __init__(self):
        self.calls = 0

    async def extract(self, prompt, source_text):
        self.calls += 1
        raise LLMRateLimitError("rate limited", retry_after=0.001)


class _MockPayloadTooLargeProvider:
    name = "mock_413"
    model = "mock"

    def __init__(self):
        self.calls = 0

    async def extract(self, prompt, source_text):
        self.calls += 1
        raise LLMPayloadTooLargeError("payload too large")


class _MockSuccessProvider:
    name = "mock_success"
    model = "mock"

    def __init__(self, json_text):
        self.json_text = json_text
        self.calls = 0

    async def extract(self, prompt, source_text):
        self.calls += 1
        return LLMResponse(raw_text=self.json_text, provider=self.name, model=self.model, input_tokens_estimate=10)


@pytest.mark.asyncio
async def test_orchestrator_falls_back_on_429():
    valid_json = '{"entityName": "TestCo", "canonicalEntityName": null, "data": {"employeeCount": null, "batch": null, "tags": [], "website": null}}'
    rate_limited = _MockRateLimitedProvider()
    success = _MockSuccessProvider(valid_json)

    orchestrator = LLMOrchestrator(providers=[rate_limited, success])
    orchestrator.retry_policy.max_attempts = 1  # fail fast to keep test quick

    result = await orchestrator.extract("STARTUP", StartupContent, raw_text="TestCo is a startup.")
    assert result.success is True
    assert result.provider_used == "mock_success"
    assert orchestrator.metrics["provider_fallback_count"] >= 1


@pytest.mark.asyncio
async def test_orchestrator_falls_back_on_413():
    valid_json = '{"entityName": "TestCo", "canonicalEntityName": null, "data": {"employeeCount": null, "batch": null, "tags": [], "website": null}}'
    too_large = _MockPayloadTooLargeProvider()
    success = _MockSuccessProvider(valid_json)

    orchestrator = LLMOrchestrator(providers=[too_large, success])
    result = await orchestrator.extract("STARTUP", StartupContent, raw_text="TestCo is a startup.")
    assert result.success is True
    assert orchestrator.metrics["payload_too_large_413"] >= 1


@pytest.mark.asyncio
async def test_orchestrator_reports_failure_when_all_providers_fail():
    p1 = _MockRateLimitedProvider()
    p2 = _MockPayloadTooLargeProvider()
    orchestrator = LLMOrchestrator(providers=[p1, p2])
    orchestrator.retry_policy.max_attempts = 1
    result = await orchestrator.extract("STARTUP", StartupContent, raw_text="TestCo is a startup.")
    assert result.success is False
    assert result.data is None
