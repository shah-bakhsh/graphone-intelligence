"""Local CSV export - flattens nested record dicts for spreadsheet use.
Serves as the local fallback for the Google Sheets exporter (spec section
29: "If credentials are unavailable ... provide a local CSV/Excel fallback")."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any


def _flatten(d: dict[str, Any], parent_key: str = "") -> dict[str, Any]:
    items: dict[str, Any] = {}
    for k, v in d.items():
        key = f"{parent_key}.{k}" if parent_key else k
        if isinstance(v, dict):
            items.update(_flatten(v, key))
        elif isinstance(v, list):
            items[key] = "; ".join(str(x) for x in v)
        else:
            items[key] = v
    return items


def export_csv(records: list[dict[str, Any]], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not records:
        path.write_text("")
        return path

    flattened = [_flatten(r) for r in records]
    fieldnames: list[str] = []
    for row in flattened:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)

    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(flattened)
    return path
