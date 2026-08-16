"""PapersWithCode research paper crawler using the public REST API.

PapersWithCode often provides direct repository linkage, reducing reliance
on GitHub-URL guessing from free text.
"""
from __future__ import annotations

import logging
from typing import Any, AsyncIterator

from src.crawlers.base import BaseCrawler, RawDocument

logger = logging.getLogger("graphone.crawlers.paperswithcode")

PWC_API_URL = "https://paperswithcode.com/api/v1/papers/"
PAGE_SIZE = 50


class PapersWithCodeCrawler(BaseCrawler):
    source_name = "paperswithcode"

    def __init__(self, http_client, target_count: int = 1000):
        super().__init__(http_client)
        self.target_count = target_count

    async def discover(self) -> AsyncIterator[str]:
        pages = (self.target_count // PAGE_SIZE) + 1
        for page in range(1, pages + 1):
            yield str(page)

    async def fetch(self, identifier: str) -> RawDocument:
        resp = await self.http.get(PWC_API_URL, params={"page": identifier, "items_per_page": PAGE_SIZE})
        return RawDocument(
            source_name=self.source_name,
            source_url=f"{PWC_API_URL}?page={identifier}",
            json_payload=resp.json(),
        )

    def parse(self, doc: RawDocument) -> list[dict[str, Any]]:
        if not doc.json_payload:
            return []
        results = doc.json_payload.get("results", [])
        records: list[dict[str, Any]] = []
        for item in results:
            title = item.get("title")
            paper_url = item.get("url_abs") or item.get("url_pdf")
            if not title or not paper_url:
                continue
            authors = item.get("authors") or []
            published = item.get("published")
            repo_url = None
            repository = item.get("repository")
            if isinstance(repository, dict):
                repo_url = repository.get("url")

            records.append({
                "title": title,
                "authors": authors,
                "paper_url": paper_url,
                "published_date": published,
                "candidate_github_urls": [repo_url] if repo_url else [],
                "source_url": paper_url,
            })
        return records
