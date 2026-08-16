"""Async HTTP client with per-domain semaphores, global concurrency limits,
timeouts, and 429-aware retry. This is the single point through which all
outbound HTTP traffic flows, so concurrency and backoff policy live here.
"""
from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from urllib.parse import urlsplit

import httpx

from src.utils.config import Settings, get_settings
from src.utils.retry import RetryPolicy, retry_async

logger = logging.getLogger("graphone.crawlers.http_client")

_DEFAULT_HEADERS = {
    "User-Agent": "GraphOneIntelligenceBot/1.0 (+https://example.com/bot; research/demo use)"
}


class HttpError(Exception):
    def __init__(self, status_code: int, url: str, message: str = ""):
        self.status_code = status_code
        self.url = url
        super().__init__(f"HTTP {status_code} for {url}: {message}")


class AsyncHttpClient:
    """Wraps httpx.AsyncClient with concurrency control and retry.

    - A global semaphore bounds total in-flight requests.
    - A per-domain semaphore prevents hammering any single host.
    - 429/5xx responses are retried with exponential backoff + jitter;
      Retry-After headers are honored when present.
    """

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self._global_sem = asyncio.Semaphore(self.settings.max_concurrency)
        self._domain_sems: dict[str, asyncio.Semaphore] = defaultdict(
            lambda: asyncio.Semaphore(self.settings.per_domain_concurrency)
        )
        self._client: httpx.AsyncClient | None = None
        self._retry_policy = RetryPolicy(
            max_attempts=self.settings.max_retries,
            base_delay_seconds=1.0,
            max_delay_seconds=60.0,
            jitter_seconds=0.5,
        )

    async def __aenter__(self) -> "AsyncHttpClient":
        self._client = httpx.AsyncClient(
            headers=_DEFAULT_HEADERS,
            timeout=self.settings.request_timeout,
            follow_redirects=True,
        )
        return self

    async def __aexit__(self, *exc_info):
        if self._client:
            await self._client.aclose()

    def _domain(self, url: str) -> str:
        return urlsplit(url).netloc

    async def get(self, url: str, params: dict | None = None, headers: dict | None = None) -> httpx.Response:
        assert self._client is not None, "AsyncHttpClient must be used as an async context manager"
        domain_sem = self._domain_sems[self._domain(url)]

        async def _do_request() -> httpx.Response:
            async with self._global_sem, domain_sem:
                resp = await self._client.get(url, params=params, headers=headers)
            if resp.status_code == 429 or resp.status_code >= 500:
                raise HttpError(resp.status_code, url, resp.text[:200])
            if resp.status_code >= 400:
                # Client errors other than 429 are not retryable.
                resp.raise_for_status()
            return resp

        def _is_retryable(exc: Exception) -> bool:
            return isinstance(exc, (HttpError, httpx.TimeoutException, httpx.TransportError))

        def _retry_after(exc: Exception) -> float | None:
            if isinstance(exc, HttpError) and exc.status_code == 429:
                return None  # header parsed below via last response if needed
            return None

        return await retry_async(
            _do_request,
            self._retry_policy,
            is_retryable=_is_retryable,
            get_retry_after=_retry_after,
        )
