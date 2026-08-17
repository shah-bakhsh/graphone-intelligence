"""Loads the canonical entity + alias registry (seed_entities.csv)."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from src.resolution.normalizer import normalize_entity_name

DEFAULT_SEED_PATH = Path(__file__).resolve().parents[2] / "data" / "seed_entities.csv"


@dataclass
class AliasRegistry:
    canonical_names: list[str]
    alias_to_canonical: dict[str, str]  # normalized alias -> canonical name

    def lookup_exact(self, raw_name: str) -> str | None:
        return self.alias_to_canonical.get(normalize_entity_name(raw_name))


def load_alias_registry(path: Path | str = DEFAULT_SEED_PATH) -> AliasRegistry:
    path = Path(path)
    canonical_names: list[str] = []
    alias_to_canonical: dict[str, str] = {}

    if not path.exists():
        return AliasRegistry(canonical_names=[], alias_to_canonical={})

    with open(path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            canonical = (row.get("canonical_name") or "").strip()
            if not canonical:
                continue
            canonical_names.append(canonical)
            alias_to_canonical[normalize_entity_name(canonical)] = canonical
            raw_aliases = (row.get("aliases") or "").strip()
            for alias in raw_aliases.split("|"):
                alias = alias.strip()
                if alias:
                    alias_to_canonical[normalize_entity_name(alias)] = canonical

    return AliasRegistry(canonical_names=canonical_names, alias_to_canonical=alias_to_canonical)
