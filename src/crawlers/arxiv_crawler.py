"""arXiv research paper crawler using the official public Atom API.

No API key required. Etiquette: max ~1 request / 3 seconds, enforced via
the shared per-domain semaphore in AsyncHttpClient plus an explicit sleep.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, AsyncIterator
from xml.etree import ElementTree

from src.crawlers.base import BaseCrawler, RawDocument
from src.extraction.github_extractor import find_candidate_github_urls

logger = logging.getLogger("graphone.crawlers.arxiv")

ARXIV_API_URL = "http://export.arxiv.org/api/query"
_NS = {"atom": "http://www.w3.org/2005/Atom"}

DEFAULT_CATEGORIES = ["cs.AI", "cs.CL", "cs.LG", "cs.MA", "cs.NE", "cs.CV", "cs.RO", "stat.ML"]
PAGE_SIZE = 100


class ArxivCrawler(BaseCrawler):
    source_name = "arxiv"

    def __init__(self, http_client, categories: list[str] | None = None, target_count: int = 1000):
        super().__init__(http_client)
        self.categories = categories or DEFAULT_CATEGORIES
        self.target_count = target_count

    async def discover(self) -> AsyncIterator[str]:
        """Yield paging 'identifiers' encoded as 'category:start' strings."""
        per_category_target = max(1, self.target_count // len(self.categories))
        for category in self.categories:
            fetched = 0
            start = 0
            while fetched < per_category_target:
                yield f"{category}:{start}"
                fetched += PAGE_SIZE
                start += PAGE_SIZE

    async def fetch(self, identifier: str) -> RawDocument:
        category, start = identifier.split(":")
        params = {
            "search_query": f"cat:{category}",
            "start": int(start),
            "max_results": PAGE_SIZE,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
        resp = await self.http.get(ARXIV_API_URL, params=params)
        await asyncio.sleep(3.0)  # arXiv API etiquette: >=3s between requests
        return RawDocument(
            source_name=self.source_name,
            source_url=f"{ARXIV_API_URL}?search_query=cat:{category}&start={start}",
            html=resp.text,
        )

    def parse(self, doc: RawDocument) -> list[dict[str, Any]]:
        if not doc.html:
            return []
        try:
            root = ElementTree.fromstring(doc.html)
        except ElementTree.ParseError as exc:
            logger.error("arxiv XML parse error: %s", exc)
            return []

        records: list[dict[str, Any]] = []
        for entry in root.findall("atom:entry", _NS):
            try:
                title_el = entry.find("atom:title", _NS)
                summary_el = entry.find("atom:summary", _NS)
                published_el = entry.find("atom:published", _NS)
                id_el = entry.find("atom:id", _NS)

                title = title_el.text.strip().replace("\n", " ") if title_el is not None and title_el.text else None
                summary = summary_el.text.strip() if summary_el is not None and summary_el.text else ""
                published = published_el.text.strip() if published_el is not None and published_el.text else None
                paper_url = id_el.text.strip() if id_el is not None and id_el.text else None

                if not title or not paper_url:
                    continue

                authors = [
                    name_el.text.strip()
                    for author_el in entry.findall("atom:author", _NS)
                    for name_el in [author_el.find("atom:name", _NS)]
                    if name_el is not None and name_el.text
                ]

                candidate_repos = find_candidate_github_urls(summary)

                records.append({
                    "title": title,
                    "authors": authors,
                    "paper_url": paper_url,
                    "published_date": published,
                    "candidate_github_urls": candidate_repos,
                    "source_url": paper_url,
                })
            except Exception as exc:  # noqa: BLE001
                logger.warning("skipping malformed arxiv entry: %s", exc)
                continue
        return records
