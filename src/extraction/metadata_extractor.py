"""Generic page metadata extraction (title, author, description) used to
enrich records and to feed the LLM prompt with high-confidence context."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from bs4 import BeautifulSoup


@dataclass
class PageMetadata:
    title: Optional[str]
    description: Optional[str]
    author: Optional[str]
    canonical_url: Optional[str]


def extract_page_metadata(html: str) -> PageMetadata:
    if not html:
        return PageMetadata(None, None, None, None)
    soup = BeautifulSoup(html, "lxml")

    title = None
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title and og_title.get("content"):
        title = og_title["content"].strip()

    description = None
    for attr, value in [("name", "description"), ("property", "og:description")]:
        tag = soup.find("meta", attrs={attr: value})
        if tag and tag.get("content"):
            description = tag["content"].strip()
            break

    author = None
    for attr, value in [("name", "author"), ("property", "article:author")]:
        tag = soup.find("meta", attrs={attr: value})
        if tag and tag.get("content"):
            author = tag["content"].strip()
            break

    canonical_url = None
    link_tag = soup.find("link", attrs={"rel": "canonical"})
    if link_tag and link_tag.get("href"):
        canonical_url = link_tag["href"].strip()

    return PageMetadata(title=title, description=description, author=author, canonical_url=canonical_url)
