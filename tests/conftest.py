"""Shared pytest fixtures. Ensures tests run against a clean, isolated
environment (no reliance on a real .env file) and pytest-asyncio auto mode
is honored via pyproject.toml."""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("ENVIRONMENT", "test")
