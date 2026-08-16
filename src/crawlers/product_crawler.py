"""Product source adapter: Product Hunt GraphQL API.

Requires a Product Hunt developer OAuth token (PRODUCTHUNT_TOKEN). When no
token is configured, `fetch()` returns a skipped document rather than
fabricating data - the pipeline logs this as a documented limitation and
demo mode falls back to data/sample/products.json.
"""
from __future__ import annotations

import logging
import os
from typing import Any, AsyncIterator

from src.crawlers.base import BaseCrawler, RawDocument

logger = logging.getLogger("graphone.crawlers.product")

PH_GRAPHQL_URL = "https://api.producthunt.com/v2/api/graphql"
PAGE_SIZE = 50

_QUERY = """
query Posts($after: String) {
  posts(first: %d, after: $after, order: NEWEST) {
    edges {
      node {
        id
        name
        tagline
        url
        website
        pricingType
        makers { name }
      }
    }
    pageInfo { hasNextPage endCursor }
  }
}
""" % PAGE_SIZE

_PRICING_MAP = {
    "free": "FREE",
    "freemium": "FREEMIUM",
    "paid": "PAID",
    "enterprise": "ENTERPRISE",
}


class ProductCrawler(BaseCrawler):
    source_name = "producthunt"

    def __init__(self, http_client, target_count: int = 1000):
        super().__init__(http_client)
        self.target_count = target_count
        self.token = os.getenv("PRODUCTHUNT_TOKEN")

    async def discover(self) -> AsyncIterator[str]:
        pages = (self.target_count // PAGE_SIZE) + 1
        cursor = ""
        for _ in range(pages):
            yield cursor  # cursor state is carried via fetch() return value in a real impl
            # NOTE: true cursor-based pagination requires stateful chaining
            # between fetch() calls; see docs/troubleshooting.md for the
            # documented limitation of the simplified discover() generator
            # used in this demo-scale adapter.

    async def fetch(self, identifier: str) -> RawDocument:
        if not self.token:
            return RawDocument(
                source_name=self.source_name,
                source_url=PH_GRAPHQL_URL,
                status="skipped",
                error="PRODUCTHUNT_TOKEN not configured",
            )
        headers = {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}
        # httpx GET does not carry a JSON body; ProductHunt's GraphQL API
        # supports POST. AsyncHttpClient.get is used elsewhere in this repo
        # for read-only REST/RSS sources - GraphQL POST is issued directly
        # here via the underlying httpx client for clarity.
        import httpx
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                PH_GRAPHQL_URL,
                headers=headers,
                json={"query": _QUERY, "variables": {"after": identifier or None}},
            )
            resp.raise_for_status()
            payload = resp.json()
        return RawDocument(source_name=self.source_name, source_url=PH_GRAPHQL_URL, json_payload=payload)

    def parse(self, doc: RawDocument) -> list[dict[str, Any]]:
        if not doc.json_payload:
            return []
        edges = doc.json_payload.get("data", {}).get("posts", {}).get("edges", [])
        records: list[dict[str, Any]] = []
        for edge in edges:
            node = edge.get("node", {})
            name = node.get("name")
            if not name:
                continue
            makers = node.get("makers") or []
            startup_name = makers[0]["name"] if makers else name
            raw_pricing = (node.get("pricingType") or "").lower()
            records.append({
                "startupName": startup_name,
                "productName": name,
                "tagline": node.get("tagline"),
                "url": node.get("website") or node.get("url"),
                "pricingModel": _PRICING_MAP.get(raw_pricing),  # None if unknown - never guessed
                "source_url": node.get("url") or PH_GRAPHQL_URL,
            })
        return records


class GitHubTrendingProductCrawler(BaseCrawler):
    """Crawls AI developer tools, frameworks, and products from GitHub with live metrics."""

    source_name = "github_trending"

    def __init__(self, http_client, target_count: int = 1000, github_token: str | None = None):
        super().__init__(http_client)
        self.target_count = target_count
        self.token = github_token or os.getenv("GITHUB_TOKEN")
        self.topics = ["artificial-intelligence", "llm", "generative-ai", "machine-learning", "ai-agents"]

    async def discover(self) -> AsyncIterator[str]:
        per_topic = max(1, (self.target_count // (len(self.topics) * 100)) + 1)
        for topic in self.topics:
            for page in range(1, per_topic + 1):
                yield f"{topic}:{page}"

    async def fetch(self, identifier: str) -> RawDocument:
        topic, page = identifier.split(":")
        url = f"https://api.github.com/search/repositories?q=topic:{topic}+stars:>50&sort=stars&order=desc&per_page=100&page={page}"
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
            name = item.get("name")
            owner = (item.get("owner") or {}).get("login")
            if not name or not owner:
                continue
            records.append({
                "startupName": owner,
                "productName": name,
                "tagline": (item.get("description") or "")[:300],
                "url": item.get("homepage") or item.get("html_url"),
                "pricingModel": "FREE" if item.get("license") else None,
                "source_url": item.get("html_url"),
            })
        return records

