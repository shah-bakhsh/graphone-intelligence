"""Thin re-export wrapper so deduplication call sites have a stable import
path independent of where the core hashing logic lives (src.utils.hashing)."""
from __future__ import annotations

from src.utils.hashing import fingerprint, normalize_date_component, normalize_title, normalize_url

__all__ = ["fingerprint", "normalize_url", "normalize_title", "normalize_date_component"]
