"""HTML cleaning utilities used ahead of LLM chunking (413 mitigation, step 1)."""
from __future__ import annotations

from bs4 import BeautifulSoup

_STRIP_TAGS = ["script", "style", "nav", "header", "footer", "aside", "form", "iframe", "noscript", "svg"]


def strip_boilerplate(html: str) -> str:
    """Remove scripts/styles/nav/etc. so downstream token estimates reflect
    actual content, not markup noise. First step of the 413 mitigation
    pipeline described in the spec (HTML -> strip -> main content -> chunk)."""
    if not html:
        return ""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(_STRIP_TAGS):
        tag.decompose()
    for comment in soup.find_all(string=lambda s: s and s.strip().startswith("<!--")):
        comment.extract()
    return str(soup)


def collapse_whitespace(text: str) -> str:
    import re

    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]{2,}", " ", text)).strip()
