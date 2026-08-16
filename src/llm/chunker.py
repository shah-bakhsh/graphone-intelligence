"""413 payload mitigation: intelligent content reduction, never naive
truncation.

Pipeline (spec section 16):
  HTML -> strip scripts/styles/nav -> extract main content -> estimate
  tokens -> if within limit, send as-is -> else semantic chunking that
  prioritizes title/date/entity-bearing sections -> extract per chunk ->
  merge validated results.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from src.extraction.content_cleaner import collapse_whitespace, strip_boilerplate
from src.extraction.html_extractor import extract_main_content

# Rough heuristic: ~4 characters per token for English text (no tokenizer
# dependency required for this estimate; it is intentionally conservative).
CHARS_PER_TOKEN_ESTIMATE = 4


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // CHARS_PER_TOKEN_ESTIMATE)


@dataclass
class Chunk:
    index: int
    text: str
    is_priority: bool


def _split_into_sections(text: str) -> list[str]:
    """Split on paragraph boundaries, preserving order."""
    sections = re.split(r"\n\s*\n", text)
    return [s.strip() for s in sections if s.strip()]


def prepare_content_for_llm(
    html: str | None,
    raw_text: str | None,
    max_input_tokens: int,
    chunk_size_chars: int,
    chunk_overlap_chars: int,
) -> list[Chunk]:
    """Reduce content to one or more chunks safe to send to the LLM.

    If `html` is provided it is stripped of boilerplate and the main
    content extracted first; otherwise `raw_text` is used directly.
    Returns a single chunk when the content already fits within
    `max_input_tokens`; otherwise returns semantically-aware chunks with
    the title/first-paragraph section marked as priority.
    """
    if html:
        cleaned_html = strip_boilerplate(html)
        extracted = extract_main_content(cleaned_html)
        text = collapse_whitespace(extracted.text or raw_text or "")
        title = extracted.title
    else:
        text = collapse_whitespace(raw_text or "")
        title = None

    if not text:
        return []

    if estimate_tokens(text) <= max_input_tokens:
        return [Chunk(index=0, text=text, is_priority=True)]

    sections = _split_into_sections(text)
    chunks: list[Chunk] = []
    current = ""
    priority_prefix = f"TITLE: {title}\n\n" if title else ""

    for section in sections:
        candidate = (current + "\n\n" + section).strip() if current else section
        if len(candidate) > chunk_size_chars and current:
            chunks.append(Chunk(index=len(chunks), text=current, is_priority=len(chunks) == 0))
            overlap_tail = current[-chunk_overlap_chars:] if chunk_overlap_chars else ""
            current = (overlap_tail + "\n\n" + section).strip()
        else:
            current = candidate

    if current:
        chunks.append(Chunk(index=len(chunks), text=current, is_priority=len(chunks) == 0))

    if chunks and priority_prefix:
        chunks[0] = Chunk(index=0, text=priority_prefix + chunks[0].text, is_priority=True)

    return chunks
