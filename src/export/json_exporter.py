"""Local JSON export - always-available fallback output format."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def export_json(records: list[dict[str, Any]], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(records, fh, indent=2, default=str)
    return path
