from __future__ import annotations

import hashlib
from typing import Callable, Protocol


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


def _date_ranges(window_days: int) -> tuple[tuple[str, str], tuple[str, str]]:
    """(baseline, observed) GA4 relative date ranges: observed = the last N days,
    baseline = the N days immediately before that."""
    w = window_days if window_days and window_days > 0 else 28
    observed = (f"{w}daysAgo", "yesterday")
    baseline = (f"{2 * w}daysAgo", f"{w + 1}daysAgo")
    return baseline, observed


class GA4MetricsProvider:
    """Real metrics from the Google Analytics Data API (GA4).

    Compares the observed window vs the prior baseline window for the requested
    metric. Multi-tenant: ``property_for`` resolves a tenant's GA4 property
    (falling back to a default). Metrics GA4 can't answer (e.g. CRM ``pipeline``)
    or an unconfigured property defer to ``fallback`` — so the measurement loop
    keeps working while organic-search metrics become real.

    Requires the optional dependency: ``pip install -e ".[ga4]"`` and a Google
    service-account JSON with read access to the property.
    """

    # metric name -> (GA4 metric, optional default-channel-group filter)
    GA4_METRICS: dict[str, tuple[str, str | None]] = {
        "organic_sessions": ("sessions", "Organic Search"),
        "sessions": ("sessions", None),
        "conversions": ("conversions", None),
    }

    def __init__(
        self,
        property_id: str = "",
        credentials_path: str = "",
        property_for: Callable[[str], str] | None = None,
        fallback: MetricsProvider | None = None,
    ) -> None:
        self.property_id = property_id
        self.credentials_path = credentials_path
        self.property_for = property_for
        self.fallback = fallback or StubMetricsProvider()
        self._client = None

    def _client_lazy(self):
        if self._client is None:
            from google.analytics.data_v1beta import BetaAnalyticsDataClient
            from google.oauth2 import service_account

            creds = service_account.Credentials.from_service_account_file(self.credentials_path)
            self._client = BetaAnalyticsDataClient(credentials=creds)
        return self._client

    def _property(self, tenant_id: str) -> str:
        return (self.property_for(tenant_id) if self.property_for else "") or self.property_id

    def fetch(self, tenant_id: str, metric: str, window_days: int) -> tuple[float, float]:
        spec = self.GA4_METRICS.get(metric)
        prop = self._property(tenant_id)
        if spec is None or not prop:
            # Unsupported metric or no property for this tenant -> defer.
            return self.fallback.fetch(tenant_id, metric, window_days)
        ga_metric, channel = spec
        (b_start, b_end), (o_start, o_end) = _date_ranges(window_days)
        client = self._client_lazy()
        baseline = self._run(client, prop, ga_metric, channel, b_start, b_end)
        observed = self._run(client, prop, ga_metric, channel, o_start, o_end)
        return baseline, observed

    @staticmethod
    def _run(client, property_id, ga_metric, channel, start, end) -> float:
        from google.analytics.data_v1beta.types import (
            DateRange,
            Dimension,
            Filter,
            FilterExpression,
            Metric,
            RunReportRequest,
        )

        request = RunReportRequest(
            property=f"properties/{property_id}",
            metrics=[Metric(name=ga_metric)],
            date_ranges=[DateRange(start_date=start, end_date=end)],
        )
        if channel:
            request.dimensions = [Dimension(name="sessionDefaultChannelGroup")]
            request.dimension_filter = FilterExpression(
                filter=Filter(
                    field_name="sessionDefaultChannelGroup",
                    string_filter=Filter.StringFilter(value=channel),
                )
            )
        response = client.run_report(request)
        return sum(float(row.metric_values[0].value) for row in response.rows)


def make_metrics_provider(property_for: Callable[[str], str] | None = None) -> MetricsProvider:
    """GA4 provider when credentials are configured, else the deterministic stub."""
    from ..config import get_settings

    settings = get_settings()
    if settings.ga4_credentials_path:
        return GA4MetricsProvider(
            property_id=settings.ga4_property_id,
            credentials_path=settings.ga4_credentials_path,
            property_for=property_for,
            fallback=StubMetricsProvider(),
        )
    return StubMetricsProvider()
