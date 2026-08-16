"""429-specific retry policy and provider health tracking.

Builds on the generic src.utils.retry primitives but adds provider-health
bookkeeping so the orchestrator can temporarily reduce concurrency on a
failing provider and prefer a healthier one on the next call, per spec
section 15 (steps 5-6: "track provider health", "reduce concurrency").
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class ProviderHealth:
    name: str
    consecutive_failures: int = 0
    last_failure_at: float | None = None
    cooldown_until: float = 0.0

    def record_failure(self, cooldown_seconds: float) -> None:
        self.consecutive_failures += 1
        self.last_failure_at = time.time()
        self.cooldown_until = time.time() + cooldown_seconds

    def record_success(self) -> None:
        self.consecutive_failures = 0
        self.cooldown_until = 0.0

    @property
    def is_cooling_down(self) -> bool:
        return time.time() < self.cooldown_until


@dataclass
class ProviderHealthTracker:
    """Tracks per-provider health across the fallback chain."""

    providers: dict[str, ProviderHealth] = field(default_factory=dict)
    base_cooldown_seconds: float = 5.0
    max_cooldown_seconds: float = 120.0

    def get(self, name: str) -> ProviderHealth:
        if name not in self.providers:
            self.providers[name] = ProviderHealth(name=name)
        return self.providers[name]

    def report_rate_limited(self, name: str) -> None:
        health = self.get(name)
        cooldown = min(
            self.base_cooldown_seconds * (2 ** health.consecutive_failures),
            self.max_cooldown_seconds,
        )
        health.record_failure(cooldown)

    def report_success(self, name: str) -> None:
        self.get(name).record_success()

    def is_available(self, name: str) -> bool:
        return not self.get(name).is_cooling_down
