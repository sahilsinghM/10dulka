from __future__ import annotations

import hashlib
from typing import Protocol


class MetricsProvider(Protocol):
    """Source of outcome metrics for the Analytics agent.

    Returns ``(baseline, observed)`` for a metric over a window. The real
    provider queries GA4 / Search Console via MCP; Phase 1 uses a deterministic
    stub so the measurement loop is provable offline.
    """

    def fetch(self, tenant_id: str, metric: str, window_days: int) -> tuple[float, float]:
        ...


class StubMetricsProvider:
    """Deterministic metrics for tests/demo.

    Pass ``injected`` to force exact values per ``(tenant_id, metric)``;
    otherwise a stable synthetic baseline/observed is derived from the inputs so
    repeated runs are reproducible. Swap for a GA4/GSC-over-MCP provider later.
    """

    def __init__(
        self, injected: dict[tuple[str, str], tuple[float, float]] | None = None
    ) -> None:
        self._injected = injected or {}

    def fetch(self, tenant_id: str, metric: str, window_days: int) -> tuple[float, float]:
        key = (tenant_id, metric)
        if key in self._injected:
            return self._injected[key]
        baseline = 100.0
        digest = hashlib.sha256(f"{tenant_id}|{metric}|{window_days}".encode()).hexdigest()
        drift = (int(digest, 16) % 21) - 10  # deterministic -10..+10
        return baseline, baseline + drift
