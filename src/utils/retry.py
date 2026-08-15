"""Generic async retry helper with exponential backoff + jitter.

This is the shared primitive used by both the HTTP client (crawlers) and
the LLM orchestrator for 429/5xx handling. Provider-specific nuances (e.g.
Retry-After header parsing) live closer to the caller; this module only
implements the generic backoff math and retry loop.
"""
from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass
from typing import Awaitable, Callable, TypeVar

logger = logging.getLogger("graphone.retry")

T = TypeVar("T")


class RetryExhaustedError(Exception):
    """Raised when all retry attempts have been exhausted."""

    def __init__(self, attempts: int, last_error: Exception | None):
        self.attempts = attempts
        self.last_error = last_error
        super().__init__(f"Retry exhausted after {attempts} attempts: {last_error}")


@dataclass
class RetryPolicy:
    max_attempts: int = 4
    base_delay_seconds: float = 1.0
    max_delay_seconds: float = 60.0
    jitter_seconds: float = 0.5

    def compute_delay(self, attempt: int, retry_after: float | None = None) -> float:
        """Compute the delay before the next attempt.

        If the server supplied a `Retry-After` value, that takes precedence
        (clamped to max_delay_seconds). Otherwise use exponential backoff
        with jitter: base * 2^attempt + random_jitter.
        """
        if retry_after is not None:
            return min(max(retry_after, 0.0), self.max_delay_seconds)
        exp_delay = self.base_delay_seconds * (2 ** attempt)
        jitter = random.uniform(0, self.jitter_seconds)
        return min(exp_delay + jitter, self.max_delay_seconds)


async def retry_async(
    fn: Callable[[], Awaitable[T]],
    policy: RetryPolicy,
    is_retryable: Callable[[Exception], bool] = lambda e: True,
    get_retry_after: Callable[[Exception], float | None] = lambda e: None,
    on_retry: Callable[[int, Exception, float], None] | None = None,
) -> T:
    """Execute `fn` with retry/backoff according to `policy`.

    Args:
        fn: zero-arg async callable to execute.
        policy: RetryPolicy controlling attempts/backoff.
        is_retryable: predicate deciding whether an exception should trigger
            a retry (e.g. only 429/5xx/timeout, not 404).
        get_retry_after: extracts a server-provided Retry-After seconds
            value from the exception, if any.
        on_retry: optional callback(attempt, error, delay) for observability.
    """
    last_error: Exception | None = None
    for attempt in range(policy.max_attempts):
        try:
            return await fn()
        except Exception as exc:  # noqa: BLE001 - intentionally broad, filtered below
            last_error = exc
            if not is_retryable(exc) or attempt == policy.max_attempts - 1:
                break
            delay = policy.compute_delay(attempt, get_retry_after(exc))
            if on_retry:
                on_retry(attempt, exc, delay)
            else:
                logger.warning("retry attempt=%s delay=%.2fs error=%s", attempt, delay, exc)
            await asyncio.sleep(delay)
    raise RetryExhaustedError(policy.max_attempts, last_error)
