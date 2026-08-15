"""News article record schema."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.common import BaseRecord, DateSource, FreshnessStatus, RecordType


class NewsContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1)
    url: str
    summary: Optional[str] = None
    entities_mentioned: list[str] = Field(default_factory=list)
    published_date: Optional[datetime] = None
    date_source: DateSource = DateSource.UNKNOWN
    freshness_status: FreshnessStatus = FreshnessStatus.UNKNOWN
    content_hash: Optional[str] = None


class NewsRecord(BaseRecord):
    recordType: RecordType = RecordType.NEWS
    content: NewsContent
