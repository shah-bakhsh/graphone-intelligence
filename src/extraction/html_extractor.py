"""Main-content extraction from raw HTML.

Wraps trafilatura (preferred, handles boilerplate removal well) with a
BeautifulSoup fallback for pages trafilatura cannot confidently parse.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

import trafilatura
from bs4 import BeautifulSoup

logger = logging.getLogger("graphone.extraction.html")


@dataclass
class ExtractedContent:
    title: Optional[str]
    text: str
    html_cleaned: Optional[str]


def extract_main_content(html: str, url: str | None = None) -> ExtractedContent:
    """Extract the main readable content and title from a raw HTML page."""
    if not html:
        return ExtractedContent(title=None, text="", html_cleaned=None)

    text = trafilatura.extract(
        html,
        url=url,
        include_comments=False,
        include_tables=True,
        favor_precision=True,
    )
    title = None
    try:
        metadata = trafilatura.extract_metadata(html, default_url=url)
        if metadata:
            title = metadata.title
    except Exception as exc:  # noqa: BLE001
        logger.debug("trafilatura metadata extraction failed: %s", exc)

    if text:
        return ExtractedContent(title=title, text=text, html_cleaned=None)

    # Fallback: BeautifulSoup-based boilerplate stripping.
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
        tag.decompose()

    if not title:
        title_tag = soup.find("title")
        title = title_tag.get_text(strip=True) if title_tag else None

    body = soup.find("article") or soup.find("main") or soup.body or soup
    fallback_text = body.get_text(separator="\n", strip=True) if body else ""
    return ExtractedContent(title=title, text=fallback_text, html_cleaned=str(body) if body else None)
