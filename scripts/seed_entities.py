"""Prints a summary of the loaded canonical entity registry (sanity check)."""
from __future__ import annotations

from src.resolution.aliases import load_alias_registry


def main() -> None:
    registry = load_alias_registry()
    print(f"Loaded {len(registry.canonical_names)} canonical entities, "
          f"{len(registry.alias_to_canonical)} total alias mappings.")
    for name in registry.canonical_names[:10]:
        print(f"  - {name}")
    if len(registry.canonical_names) > 10:
        print(f"  ... and {len(registry.canonical_names) - 10} more")


if __name__ == "__main__":
    main()
