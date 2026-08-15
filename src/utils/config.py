"""Centralized configuration loading.

Loads layered configuration from YAML files in `config/` and overlays
environment variables (from `.env` via python-dotenv). Environment variables
always win over YAML defaults, and secrets are NEVER read from YAML.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


def _load_yaml(name: str) -> dict[str, Any]:
    path = CONFIG_DIR / name
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _env_int(key: str, default: int) -> int:
    val = os.getenv(key)
    return int(val) if val not in (None, "") else default


def _env_float(key: str, default: float) -> float:
    val = os.getenv(key)
    return float(val) if val not in (None, "") else default


def _env_str(key: str, default: str | None = None) -> str | None:
    val = os.getenv(key)
    return val if val not in (None, "") else default


@dataclass
class Settings:
    """Fully resolved runtime settings (YAML defaults + env overrides)."""

    database_url: str = "postgresql+asyncpg://graphone:graphone@localhost:5432/graphone"
    redis_url: str = "redis://localhost:6379/0"

    github_token: str | None = None
    gemini_api_key: str | None = None
    groq_api_key: str | None = None
    deepseek_api_key: str | None = None

    google_application_credentials: str | None = None
    google_sheets_spreadsheet_id: str | None = None

    max_concurrency: int = 50
    per_domain_concurrency: int = 5
    request_timeout: int = 30
    max_retries: int = 4

    llm_max_tokens: int = 6000
    llm_chunk_size: int = 4000
    llm_chunk_overlap: int = 200

    freshness_hours: int = 24

    entity_auto_threshold: float = 0.95
    entity_review_threshold: float = 0.85

    log_level: str = "INFO"
    environment: str = "development"

    raw_settings_yaml: dict[str, Any] = field(default_factory=dict)
    raw_llm_yaml: dict[str, Any] = field(default_factory=dict)
    raw_sources_yaml: dict[str, Any] = field(default_factory=dict)


def load_settings(env_file: str | None = ".env") -> Settings:
    """Load settings from YAML config files and environment variables.

    Environment variables always take precedence. This function is safe to
    call multiple times; it does not mutate global state beyond os.environ
    via dotenv (which itself does not override already-set variables).
    """
    if env_file and Path(env_file).exists():
        load_dotenv(env_file, override=False)
    else:
        load_dotenv(override=False)

    settings_yaml = _load_yaml("settings.yaml")
    llm_yaml = _load_yaml("llm.yaml")
    sources_yaml = _load_yaml("sources.yaml")

    concurrency = settings_yaml.get("concurrency", {})
    freshness = settings_yaml.get("freshness", {})
    entity = settings_yaml.get("entity_resolution", {})
    chunking = llm_yaml.get("chunking", {})

    return Settings(
        database_url=_env_str("DATABASE_URL", "postgresql+asyncpg://graphone:graphone@localhost:5432/graphone"),
        redis_url=_env_str("REDIS_URL", "redis://localhost:6379/0"),
        github_token=_env_str("GITHUB_TOKEN"),
        gemini_api_key=_env_str("GEMINI_API_KEY"),
        groq_api_key=_env_str("GROQ_API_KEY"),
        deepseek_api_key=_env_str("DEEPSEEK_API_KEY"),
        google_application_credentials=_env_str("GOOGLE_APPLICATION_CREDENTIALS"),
        google_sheets_spreadsheet_id=_env_str("GOOGLE_SHEETS_SPREADSHEET_ID"),
        max_concurrency=_env_int("MAX_CONCURRENCY", concurrency.get("max_global_concurrency", 50)),
        per_domain_concurrency=_env_int("PER_DOMAIN_CONCURRENCY", concurrency.get("per_domain_concurrency", 5)),
        request_timeout=_env_int("REQUEST_TIMEOUT", concurrency.get("request_timeout_seconds", 30)),
        max_retries=_env_int("MAX_RETRIES", concurrency.get("max_retries", 4)),
        llm_max_tokens=_env_int("LLM_MAX_TOKENS", chunking.get("max_input_tokens", 6000)),
        llm_chunk_size=_env_int("LLM_CHUNK_SIZE", chunking.get("chunk_size_chars", 4000)),
        llm_chunk_overlap=_env_int("LLM_CHUNK_OVERLAP", chunking.get("chunk_overlap_chars", 200)),
        freshness_hours=_env_int("FRESHNESS_HOURS", freshness.get("window_hours", 24)),
        entity_auto_threshold=_env_float("ENTITY_AUTO_THRESHOLD", entity.get("auto_threshold", 0.95)),
        entity_review_threshold=_env_float("ENTITY_REVIEW_THRESHOLD", entity.get("review_threshold", 0.85)),
        log_level=_env_str("LOG_LEVEL", "INFO"),
        environment=_env_str("ENVIRONMENT", "development"),
        raw_settings_yaml=settings_yaml,
        raw_llm_yaml=llm_yaml,
        raw_sources_yaml=sources_yaml,
    )


_settings_singleton: Settings | None = None


def get_settings() -> Settings:
    """Return a process-wide cached Settings instance."""
    global _settings_singleton
    if _settings_singleton is None:
        _settings_singleton = load_settings()
    return _settings_singleton
