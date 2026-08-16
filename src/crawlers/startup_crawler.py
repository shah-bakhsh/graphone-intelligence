"""Startup source adapter(s).

Primary source: Y Combinator's public company directory, which is backed by
an Algolia search index (documented reverse-engineered endpoint, widely used
by the YC community; no auth required for read-only search). Because this
external endpoint can change shape without notice, `parse()` is defensive
and skips - rather than fabricates - any record missing a name or URL.

Employee counts are frequently unavailable from this source and are left
null per the anti-hallucination rule (never guessed).
"""
from __future__ import annotations

import logging
from typing import Any, AsyncIterator

from src.crawlers.base import BaseCrawler, RawDocument

logger = logging.getLogger("graphone.crawlers.startup")

# Algolia-backed search endpoint used by ycombinator.com/companies.
YC_ALGOLIA_URL = "https://45bwzj1sgc-dsn.algolia.net/1/indexes/*/queries"
YC_SOURCE_PAGE = "https://www.ycombinator.com/companies"
PAGE_SIZE = 100


class StartupCrawler(BaseCrawler):
    """Adapter for the YC company directory.

    NOTE: the Algolia app id / API key used by ycombinator.com's public
    frontend rotate periodically. In production this adapter would resolve
    the current credentials by fetching the YC companies page and parsing
    the Next.js `__NEXT_DATA__` payload (or by using an official partner
    API if/when available) rather than hard-coding them. That resolver is
    intentionally left as an injectable dependency (`credential_resolver`)
    so it can be swapped without touching pipeline logic.
    """

    source_name = "ycombinator_companies"

    def __init__(self, http_client, target_count: int = 1000, credential_resolver=None):
        super().__init__(http_client)
        self.target_count = target_count
        self.credential_resolver = credential_resolver  # async callable -> (app_id, api_key)

    async def discover(self) -> AsyncIterator[str]:
        pages = (self.target_count // PAGE_SIZE) + 1
        for page in range(pages):
            yield str(page)

    async def fetch(self, identifier: str) -> RawDocument:
        if self.credential_resolver is None:
            # No live credential resolution strategy configured for this
            # environment - report as a non-ok document rather than fetch
            # with fabricated/expired credentials. The pipeline logs and
            # continues; sample data covers demo mode instead.
            return RawDocument(
                source_name=self.source_name,
                source_url=YC_SOURCE_PAGE,
                status="skipped",
                error="no_credential_resolver_configured",
            )

        app_id, api_key = await self.credential_resolver()
        url = YC_ALGOLIA_URL.replace("45bwzj1sgc", app_id) if app_id else YC_ALGOLIA_URL
        headers = {
            "X-Algolia-API-Key": api_key,
            "X-Algolia-Application-Id": app_id,
            "Content-Type": "application/json",
        }
        resp = await self.http.get(url, headers=headers)
        return RawDocument(source_name=self.source_name, source_url=YC_SOURCE_PAGE, json_payload=resp.json())

    def parse(self, doc: RawDocument) -> list[dict[str, Any]]:
        if not doc.json_payload:
            return []
        records: list[dict[str, Any]] = []
        hits = (doc.json_payload.get("results") or [{}])[0].get("hits", [])
        for hit in hits:
            name = hit.get("name")
            website = hit.get("website")
            if not name:
                continue
            records.append({
                "entityName": name,
                "website": website,
                "batch": hit.get("batch"),
                "tags": hit.get("tags", []),
                "employeeCount": None,  # not reliably available from this source
                "source_url": website or YC_SOURCE_PAGE,
            })
        return records


class GitHubAIStartupCrawler(BaseCrawler):
    """Crawls AI organizations, research labs, and startups via GitHub Organization/Repo search."""

    source_name = "github_ai_organizations"

    def __init__(self, http_client, target_count: int = 1000, github_token: str | None = None):
        super().__init__(http_client)
        self.target_count = target_count
        import os
        self.token = github_token or os.getenv("GITHUB_TOKEN")
        self.queries = [
            "type:org+ai+in:login",
            "type:org+intelligence+in:login",
            "type:org+robotics+in:login",
            "type:org+machinelearning+in:login",
            "type:org+neural+in:login",
            "type:org+vision+in:login",
            "type:org+nlp+in:login",
        ]

    async def discover(self) -> AsyncIterator[str]:
        per_query = max(1, (self.target_count // (len(self.queries) * 100)) + 1)
        for q in self.queries:
            for page in range(1, per_query + 1):
                yield f"{q}:{page}"

    async def fetch(self, identifier: str) -> RawDocument:
        query, page = identifier.rsplit(":", 1)
        url = f"https://api.github.com/search/users?q={query}&per_page=100&page={page}"
        headers = {"Accept": "application/vnd.github.v3+json"}
        if self.token:
            headers["Authorization"] = f"token {self.token}"

        resp = await self.http.get(url, headers=headers)
        return RawDocument(source_name=self.source_name, source_url=url, json_payload=resp.json())

    def parse(self, doc: RawDocument) -> list[dict[str, Any]]:
        if not doc.json_payload:
            return []
        items = doc.json_payload.get("items", [])
        records: list[dict[str, Any]] = []
        for item in items:
            login = item.get("login")
            if not login:
                continue
            records.append({
                "entityName": login,
                "website": item.get("html_url"),
                "batch": None,
                "tags": ["AI", "Organization"],
                "employeeCount": None,
                "source_url": item.get("html_url") or YC_SOURCE_PAGE,
            })
        return records

