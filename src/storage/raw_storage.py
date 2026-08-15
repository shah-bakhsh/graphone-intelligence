"""Persists raw fetched documents for provenance / re-processing / audit.

Storing raw payloads (not just structured output) lets the system re-run
extraction with an improved prompt or schema without re-crawling, and
provides a ground-truth artifact for the anti-hallucination provenance
checks in src.llm.validator.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from src.crawlers.base import RawDocument
from src.storage.models import RawDocumentModel
from src.utils.hashing import content_hash


async def store_raw_document(session: AsyncSession, doc: RawDocument) -> RawDocumentModel:
    payload = doc.html or (str(doc.json_payload) if doc.json_payload is not None else "")
    instance = RawDocumentModel(
        source_name=doc.source_name,
        source_url=doc.source_url,
        content_hash=content_hash(payload),
        fetched_at=doc.fetched_at,
        raw_payload=payload[:200_000] if payload else None,  # cap stored size
    )
    session.add(instance)
    return instance
