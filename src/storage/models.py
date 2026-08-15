"""SQLAlchemy ORM models for the logical tables described in spec section 23."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def _uuid() -> str:
    return str(uuid.uuid4())


class Source(Base):
    __tablename__ = "sources"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    access_method: Mapped[str] = mapped_column(String(32))
    base_url: Mapped[str] = mapped_column(String(1024))


class RawDocumentModel(Base):
    __tablename__ = "raw_documents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source_name: Mapped[str] = mapped_column(String(128), index=True)
    source_url: Mapped[str] = mapped_column(String(2048), index=True)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    raw_payload: Mapped[str | None] = mapped_column(Text, nullable=True)


class StartupModel(Base):
    __tablename__ = "startups"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    entity_name: Mapped[str] = mapped_column(String(512))
    canonical_entity_name: Mapped[str | None] = mapped_column(String(512), nullable=True, index=True)
    employee_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_name: Mapped[str] = mapped_column(String(128))
    source_url: Mapped[str] = mapped_column(String(2048))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    payload: Mapped[dict] = mapped_column(JSON)


class ProductModel(Base):
    __tablename__ = "products"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    startup_name: Mapped[str] = mapped_column(String(512))
    canonical_startup_name: Mapped[str | None] = mapped_column(String(512), nullable=True, index=True)
    pricing_model: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source_name: Mapped[str] = mapped_column(String(128))
    source_url: Mapped[str] = mapped_column(String(2048))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    payload: Mapped[dict] = mapped_column(JSON)


class ResearchPaperModel(Base):
    __tablename__ = "research_papers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(1024))
    paper_url: Mapped[str] = mapped_column(String(2048), index=True)
    github_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    github_stars: Mapped[int | None] = mapped_column(Integer, nullable=True)
    published_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    source_name: Mapped[str] = mapped_column(String(128))
    source_url: Mapped[str] = mapped_column(String(2048))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    payload: Mapped[dict] = mapped_column(JSON)


class JobModel(Base):
    __tablename__ = "jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    company: Mapped[str] = mapped_column(String(512))
    canonical_company: Mapped[str | None] = mapped_column(String(512), nullable=True, index=True)
    role: Mapped[str] = mapped_column(String(512))
    url: Mapped[str] = mapped_column(String(2048))
    published_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    freshness_status: Mapped[str] = mapped_column(String(16), default="UNKNOWN")
    source_name: Mapped[str] = mapped_column(String(128))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    payload: Mapped[dict] = mapped_column(JSON)


class NewsModel(Base):
    __tablename__ = "news"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(1024))
    url: Mapped[str] = mapped_column(String(2048))
    published_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    freshness_status: Mapped[str] = mapped_column(String(16), default="UNKNOWN")
    source_name: Mapped[str] = mapped_column(String(128))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    payload: Mapped[dict] = mapped_column(JSON)


class EntityModel(Base):
    __tablename__ = "entities"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    canonical_name: Mapped[str] = mapped_column(String(512), unique=True, index=True)


class EntityMappingModel(Base):
    __tablename__ = "entity_mappings"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    raw_name: Mapped[str] = mapped_column(String(512), index=True)
    canonical_name: Mapped[str | None] = mapped_column(String(512), nullable=True, index=True)
    method: Mapped[str] = mapped_column(String(16))
    confidence: Mapped[float] = mapped_column(Float)
    decision: Mapped[str] = mapped_column(String(16))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CrawlRunModel(Base):
    __tablename__ = "crawl_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    pipeline_name: Mapped[str] = mapped_column(String(128))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="running")
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)


class LLMRequestModel(Base):
    __tablename__ = "llm_requests"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(128))
    success: Mapped[bool] = mapped_column(Boolean)
    input_tokens_estimate: Mapped[int] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ProcessingErrorModel(Base):
    __tablename__ = "processing_errors"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    stage: Mapped[str] = mapped_column(String(64))
    source_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    identifier: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    error: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


Index("ix_research_papers_pubdate", ResearchPaperModel.published_date)
Index("ix_jobs_pubdate", JobModel.published_date)
Index("ix_news_pubdate", NewsModel.published_date)
