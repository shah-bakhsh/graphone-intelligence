"""Base crawler interface: Discovery -> Fetch -> Parse -> Normalize.

Concrete source adapters (startup_crawler, arxiv_crawler, news_crawler,
etc.) implement `discover()` and `parse()`. Validation/dedup/store happen
in the pipelines layer, keeping crawlers focused purely on acquisition.
"""
from __future__ import annotations

import abc
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, AsyncIterator, Optional

from src.crawlers.http_client import AsyncHttpClient
from src.utils.time import utcnow

logger = logging.getLogger("graphone.crawlers.base")


@dataclass
class RawDocument:
    """Output of the Fetch stage - unparsed source content plus provenance."""

    source_name: str
    source_url: str
    fetched_at: datetime = field(default_factory=utcnow)
    html: Optional[str] = None
    json_payload: Optional[Any] = None
    status: str = "ok"
    error: Optional[str] = None


class BaseCrawler(abc.ABC):
    """Common lifecycle for all source adapters."""

    source_name: str = "unspecified"

    def __init__(self, http_client: AsyncHttpClient):
        self.http = http_client

    @abc.abstractmethod
    async def discover(self) -> AsyncIterator[str]:
        """Yield URLs (or logical identifiers) to fetch."""
        raise NotImplementedError
        yield  # pragma: no cover - makes this an async generator for type checkers

    @abc.abstractmethod
    async def fetch(self, identifier: str) -> RawDocument:
        """Fetch a single item given an identifier from discover()."""
        raise NotImplementedError

    @abc.abstractmethod
    def parse(self, doc: RawDocument) -> list[dict[str, Any]]:
        """Parse a RawDocument into zero or more normalized dict records
        (pre-schema-validation). Must not raise on a single bad item -
        log and skip it instead so one bad record doesn't kill the batch."""
        raise NotImplementedError

    async def run(self, limit: Optional[int] = None) -> AsyncIterator[dict[str, Any]]:
        """Default orchestration: discover -> fetch -> parse -> yield records."""
        count = 0
        async for identifier in self.discover():
            if limit is not None and count >= limit:
                return
            try:
                doc = await self.fetch(identifier)
            except Exception as exc:  # noqa: BLE001
                logger.error("fetch failed source=%s id=%s error=%s", self.source_name, identifier, exc)
                continue
            if doc.status != "ok":
                logger.warning("skipping non-ok document source=%s id=%s error=%s",
                                self.source_name, identifier, doc.error)
                continue
            try:
                records = self.parse(doc)
            except Exception as exc:  # noqa: BLE001
                logger.error("parse failed source=%s id=%s error=%s", self.source_name, identifier, exc)
                continue
            for record in records:
                count += 1
                yield record
                if limit is not None and count >= limit:
                    return
