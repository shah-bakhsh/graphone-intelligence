"""Job posting record schema."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.common import BaseRecord, DateSource, FreshnessStatus, RecordType


class JobContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: str = Field(..., min_length=1)
    canonicalCompany: Optional[str] = None
    role: str = Field(..., min_length=1)
    url: str
    remote: Optional[bool] = None
    roleFamily: Optional[str] = None
    published_date: Optional[datetime] = None
    date_source: DateSource = DateSource.UNKNOWN
    freshness_status: FreshnessStatus = FreshnessStatus.UNKNOWN


class JobRecord(BaseRecord):
    recordType: RecordType = RecordType.JOB
    content: JobContent
