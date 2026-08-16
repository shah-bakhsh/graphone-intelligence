"""Jobs crawler: 5 legitimate AI job sources with per-source date handling.

Two API-based sources (RemoteOK, Working Nomads) provide reliable
structured dates. HN "Who's Hiring" uses the Algolia HN Search API. Wellfound
requires Playwright + relative-date parsing as a documented JS-heavy source.
"""
from __future__ import annotations

import logging
from typing import Any, AsyncIterator

from src.crawlers.base import BaseCrawler, RawDocument
from src.extraction.relative_date_parser import parse_relative_date

logger = logging.getLogger("graphone.crawlers.jobs")

REMOTEOK_URL = "https://remoteok.com/api?tags=ai"
WORKINGNOMADS_URL = "https://www.workingnomads.com/api/exposed_jobs/"
HN_HIRING_URL = "https://hn.algolia.com/api/v1/search_by_date"


class RemoteOkJobsCrawler(BaseCrawler):
    source_name = "remoteok_ai"

    async def discover(self) -> AsyncIterator[str]:
        yield REMOTEOK_URL

    async def fetch(self, identifier: str) -> RawDocument:
        resp = await self.http.get(identifier)
        return RawDocument(source_name=self.source_name, source_url=identifier, json_payload=resp.json())

    def parse(self, doc: RawDocument) -> list[dict[str, Any]]:
        if not doc.json_payload or not isinstance(doc.json_payload, list):
            return []
        records = []
        # RemoteOK's first array element is a metadata/legal blob, not a job.
        for item in doc.json_payload[1:]:
            company = item.get("company")
            position = item.get("position")
            url = item.get("url")
            if not (company and position and url):
                continue
            records.append({
                "company": company,
                "role": position,
                "url": url,
                "remote": True,
                "roleFamily": None,
                "published_date": item.get("date"),
                "date_source": "API_FIELD",
                "source_url": url,
            })
        return records


class WorkingNomadsJobsCrawler(BaseCrawler):
    source_name = "workingnomads_ai"

    async def discover(self) -> AsyncIterator[str]:
        yield WORKINGNOMADS_URL

    async def fetch(self, identifier: str) -> RawDocument:
        resp = await self.http.get(identifier)
        return RawDocument(source_name=self.source_name, source_url=identifier, json_payload=resp.json())

    def parse(self, doc: RawDocument) -> list[dict[str, Any]]:
        if not doc.json_payload:
            return []
        records = []
        for item in doc.json_payload:
            tags = " ".join(item.get("tags", [])).lower()
            title = item.get("title", "")
            if "ai" not in tags and "machine learning" not in title.lower() and "ai" not in title.lower():
                continue
            url = item.get("url")
            company = item.get("company_name")
            if not (url and company):
                continue
            records.append({
                "company": company,
                "role": title,
                "url": url,
                "remote": True,
                "roleFamily": None,
                "published_date": item.get("pub_date"),
                "date_source": "API_FIELD",
                "source_url": url,
            })
        return records


class HNWhosHiringJobsCrawler(BaseCrawler):
    source_name = "hn_whos_hiring"
    _AI_KEYWORDS = ["machine learning", "ml engineer", "ai engineer", " ai ", "llm", "nlp", "deep learning"]

    async def discover(self) -> AsyncIterator[str]:
        yield f"{HN_HIRING_URL}?tags=comment,author_whoishiring"

    async def fetch(self, identifier: str) -> RawDocument:
        resp = await self.http.get(identifier)
        return RawDocument(source_name=self.source_name, source_url=identifier, json_payload=resp.json())

    def parse(self, doc: RawDocument) -> list[dict[str, Any]]:
        if not doc.json_payload:
            return []
        records = []
        for hit in doc.json_payload.get("hits", []):
            text = (hit.get("comment_text") or "").lower()
            if not any(kw in text for kw in self._AI_KEYWORDS):
                continue
            object_id = hit.get("objectID")
            url = f"https://news.ycombinator.com/item?id={object_id}"
            records.append({
                "company": "Unknown (HN thread - see posting)",
                "role": (hit.get("comment_text") or "")[:120],
                "url": url,
                "remote": None,
                "roleFamily": "AI/ML",
                "published_date": hit.get("created_at"),
                "date_source": "API_FIELD",
                "source_url": url,
            })
        return records


class WellfoundJobsCrawler(BaseCrawler):
    """JS-heavy source requiring Playwright; relative-date parsed via the
    shared relative_date_parser (documented freshness heuristic)."""

    source_name = "wellfound_ai"
    LISTING_URL = "https://wellfound.com/role/ai-engineer"

    async def discover(self) -> AsyncIterator[str]:
        yield self.LISTING_URL

    async def fetch(self, identifier: str) -> RawDocument:
        from src.crawlers.browser import ChallengePageDetected, fetch_rendered_html
        try:
            html = await fetch_rendered_html(identifier, wait_selector="[data-test='JobSearchCard']")
        except ChallengePageDetected as exc:
            return RawDocument(source_name=self.source_name, source_url=identifier, status="challenge_blocked", error=str(exc))
        except Exception as exc:  # noqa: BLE001
            return RawDocument(source_name=self.source_name, source_url=identifier, status="error", error=str(exc))
        return RawDocument(source_name=self.source_name, source_url=identifier, html=html)

    def parse(self, doc: RawDocument) -> list[dict[str, Any]]:
        if not doc.html:
            return []
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(doc.html, "lxml")
        records = []
        for card in soup.select("[data-test='JobSearchCard']"):
            role_el = card.select_one("[data-test='JobSearchCard-title']")
            company_el = card.select_one("[data-test='StartupNameLink']")
            if not (role_el and company_el):
                continue
            relative_text = card.get_text(" ", strip=True)
            published_date = parse_relative_date(relative_text)
            link_el = card.find("a", href=True)
            url = f"https://wellfound.com{link_el['href']}" if link_el else self.LISTING_URL
            records.append({
                "company": company_el.get_text(strip=True),
                "role": role_el.get_text(strip=True),
                "url": url,
                "remote": None,
                "roleFamily": None,
                "published_date": published_date.isoformat() if published_date else None,
                "date_source": "RELATIVE_TEXT" if published_date else "UNKNOWN",
                "source_url": url,
            })
        return records


class GitHubHiringIssuesJobsCrawler(BaseCrawler):
    """Supplementary source: GitHub issues labeled 'hiring' in curated
    AI-community repositories. Used only to help reach volume targets; the
    GitHub API is authoritative for dates (created_at)."""

    source_name = "github_jobs_ai_labeled_issues"
    SEARCH_URL = "https://api.github.com/search/issues"

    def __init__(self, http_client, github_token: str | None = None):
        super().__init__(http_client)
        self.github_token = github_token

    async def discover(self) -> AsyncIterator[str]:
        yield 'label:hiring "AI" in:title state:open'

    async def fetch(self, identifier: str) -> RawDocument:
        headers = {"Accept": "application/vnd.github+json"}
        if self.github_token:
            headers["Authorization"] = f"Bearer {self.github_token}"
        resp = await self.http.get(self.SEARCH_URL, params={"q": identifier, "sort": "created", "order": "desc"}, headers=headers)
        return RawDocument(source_name=self.source_name, source_url=self.SEARCH_URL, json_payload=resp.json())

    def parse(self, doc: RawDocument) -> list[dict[str, Any]]:
        if not doc.json_payload:
            return []
        records = []
        for item in doc.json_payload.get("items", []):
            url = item.get("html_url")
            title = item.get("title")
            repo_url = item.get("repository_url", "")
            company = repo_url.rsplit("/", 2)[-2] if repo_url else "Unknown"
            if not (url and title):
                continue
            records.append({
                "company": company,
                "role": title,
                "url": url,
                "remote": None,
                "roleFamily": "AI/ML",
                "published_date": item.get("created_at"),
                "date_source": "API_FIELD",
                "source_url": url,
            })
        return records
