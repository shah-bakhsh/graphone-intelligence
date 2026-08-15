"""Research paper record schema."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.schemas.common import BaseRecord, RecordType


class ResearchContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1)
    authors: list[str] = Field(default_factory=list)
    paper_url: str
    github_url: Optional[str] = Field(default=None, description="Only set after live GitHub validation")
    github_stars: Optional[int] = Field(default=None, ge=0, description="Only set from a live GitHub API call")
    github_checked_at: Optional[datetime] = None
    published_date: Optional[datetime] = None

    @field_validator("paper_url")
    @classmethod
    def valid_paper_url(cls, v: str) -> str:
        if not (v.startswith("http://") or v.startswith("https://")):
            raise ValueError("paper_url must be an absolute http(s) URL")
        return v

    @field_validator("github_url")
    @classmethod
    def valid_github_url(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and "github.com" not in v:
            raise ValueError("github_url must point to github.com")
        return v


class ResearchRecord(BaseRecord):
    recordType: RecordType = RecordType.RESEARCH_PAPER
    content: ResearchContent
