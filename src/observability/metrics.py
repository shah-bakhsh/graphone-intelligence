"""In-process metrics counters (spec section 26).

For a real production deployment these would be exported to
Prometheus/StatsD; this module keeps a simple thread-safe-enough (asyncio
single-threaded) in-memory registry sufficient for demo mode and unit
tests, with a clean interface so a real exporter can be swapped in later.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field


@dataclass
class MetricsRegistry:
    counters: dict[str, int] = field(default_factory=lambda: defaultdict(int))

    def increment(self, name: str, amount: int = 1) -> None:
        self.counters[name] += amount

    def get(self, name: str) -> int:
        return self.counters.get(name, 0)

    def snapshot(self) -> dict[str, int]:
        return dict(self.counters)


# Standard metric names used across the pipeline (spec section 26).
METRIC_NAMES = [
    "urls_discovered", "urls_fetched", "fetch_success", "fetch_failure",
    "records_extracted", "duplicates", "fresh_records", "stale_records",
    "llm_calls", "llm_failures", "rate_limit_429", "payload_too_large_413",
    "provider_fallback_count", "schema_validation_failures",
]

_global_registry = MetricsRegistry()


def get_global_metrics() -> MetricsRegistry:
    return _global_registry
