"""Tests for the 413-mitigation chunking pipeline."""
from __future__ import annotations

from src.llm.chunker import estimate_tokens, prepare_content_for_llm


def test_small_document_returns_single_chunk():
    text = "This is a short document about AI."
    chunks = prepare_content_for_llm(None, text, max_input_tokens=1000, chunk_size_chars=4000, chunk_overlap_chars=200)
    assert len(chunks) == 1
    assert chunks[0].is_priority is True


def test_empty_content_returns_no_chunks():
    chunks = prepare_content_for_llm(None, "", max_input_tokens=1000, chunk_size_chars=4000, chunk_overlap_chars=200)
    assert chunks == []


def test_oversized_document_is_chunked():
    paragraph = "This is a sentence about artificial intelligence research. " * 50
    big_text = "\n\n".join([paragraph] * 20)  # ~63,000 chars
    chunks = prepare_content_for_llm(None, big_text, max_input_tokens=500, chunk_size_chars=2000, chunk_overlap_chars=100)
    assert len(chunks) > 1
    assert chunks[0].is_priority is True
    for chunk in chunks:
        assert estimate_tokens(chunk.text) > 0


def test_chunks_preserve_total_content_roughly():
    paragraph = "AI research paragraph text here for testing purposes only. " * 30
    big_text = "\n\n".join([paragraph] * 10)
    chunks = prepare_content_for_llm(None, big_text, max_input_tokens=300, chunk_size_chars=1500, chunk_overlap_chars=50)
    combined_length = sum(len(c.text) for c in chunks)
    # Overlap means combined length is >= original length, never drastically less
    # (i.e. we are not silently truncating away content).
    assert combined_length >= len(big_text)


def test_html_input_extracts_main_content_before_chunking():
    html = "<html><head><script>var x=1;</script></head><body><article><p>Real content about AI.</p></article></body></html>"
    chunks = prepare_content_for_llm(html, None, max_input_tokens=1000, chunk_size_chars=4000, chunk_overlap_chars=200)
    assert len(chunks) == 1
    assert "var x=1" not in chunks[0].text
    assert "Real content about AI" in chunks[0].text
