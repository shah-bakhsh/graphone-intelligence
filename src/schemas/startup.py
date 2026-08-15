"""Startup record schema."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.common import BaseRecord, RecordType


class StartupData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    employeeCount: Optional[int] = Field(default=None, ge=0)
    batch: Optional[str] = None
    tags: list[str] = Field(default_factory=list)
    website: Optional[str] = None


class StartupContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entityName: str = Field(..., min_length=1)
    canonicalEntityName: Optional[str] = Field(
        default=None, description="Populated by entity resolution, null until resolved"
    )
    data: StartupData = Field(default_factory=StartupData)


class StartupRecord(BaseRecord):
    recordType: RecordType = RecordType.STARTUP
    content: StartupContent
