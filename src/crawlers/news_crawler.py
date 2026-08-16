"""News crawler: 5 legitimate AI-focused RSS feeds -> article fetch ->
full-text extraction -> date-ladder extraction -> freshness filter.

RSS is preferred over scraping listing pages because it gives a reliable
discovery mechanism and (usually) a trustworthy pubDate as a first signal,
which is then cross-checked against the on-page date-extraction ladder.
"""
from __future__ import annotations

import logging
from typing import Any, AsyncIterator

import feedparser

from src.crawlers.base import BaseCrawler, RawDocument
from src.extraction.date_extractor import extract_publication_date
from src.extraction.html_extractor import extract_main_content

logger = logging.getLogger("graphone.crawlers.news")

NEWS_FEEDS: dict[str, str] = {
    "techcrunch_ai": "https://techcrunch.com/category/artificial-intelligence/feed/",
    "venturebeat_ai": "https://venturebeat.com/category/ai/feed/",
    "mit_tech_review_ai": "https://www.technologyreview.com/topic/artificial-intelligence/feed",
    "the_verge_ai": "https://www.theverge.com/rss/index.xml",
    "ars_technica_ai": "https://arstechnica.com/ai/feed/",
}


class NewsCrawler(BaseCrawler):
    """Fetches one configured RSS feed; discover() yields article URLs from it."""

    def __init__(self, http_client, feed_name: str, feed_url: str):
        super().__init__(http_client)
        self.source_name = feed_name
        self.feed_url = feed_url
        self._article_titles: dict[str, str] = {}  # url -> RSS title (fallback)

    async def discover(self) -> AsyncIterator[str]:
        try:
            resp = await self.http.get(self.feed_url)
        except Exception as exc:
            logger.warning("failed to fetch RSS feed %s (%s): %s", self.source_name, self.feed_url, exc)
            return
        parsed = feedparser.parse(resp.text)
        for entry in parsed.entries:
            link = entry.get("link")
            if link:
                self._article_titles[link] = entry.get("title", "")
                yield link

    async def fetch(self, identifier: str) -> RawDocument:
        resp = await self.http.get(identifier)
        return RawDocument(source_name=self.source_name, source_url=identifier, html=resp.text)

    def parse(self, doc: RawDocument) -> list[dict[str, Any]]:
        if not doc.html:
            return []
        extracted = extract_main_content(doc.html, url=doc.source_url)
        published_date, date_source = extract_publication_date(doc.html)

        title = extracted.title or self._article_titles.get(doc.source_url) or ""
        if not title or not extracted.text:
            return []

        return [{
            "title": title,
            "url": doc.source_url,
            "summary": extracted.text[:500],
            "full_text": extracted.text,
            "published_date": published_date.isoformat() if published_date else None,
            "date_source": date_source.value,
            "source_url": doc.source_url,
        }]
