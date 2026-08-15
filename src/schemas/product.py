"""Product record schema."""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.common import BaseRecord, RecordType


class PricingModel(str, Enum):
    FREE = "FREE"
    FREEMIUM = "FREEMIUM"
    PAID = "PAID"
    ENTERPRISE = "ENTERPRISE"


class ProductContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    startupName: str = Field(..., min_length=1)
    canonicalStartupName: Optional[str] = None
    productName: Optional[str] = None
    pricingModel: Optional[PricingModel] = Field(
        default=None,
        description="Null when pricing cannot be reliably established - never guessed.",
    )
    tagline: Optional[str] = None
    url: Optional[str] = None


class ProductRecord(BaseRecord):
    recordType: RecordType = RecordType.PRODUCT
    content: ProductContent
