"""Tests for the GA4 connector wiring. The live API path needs credentials +
network, so these cover the pure logic + graceful fallback (offline)."""

from __future__ import annotations

from agentic_marketing.tools.metrics import (
    GA4MetricsProvider,
    StubMetricsProvider,
    _date_ranges,
    make_metrics_provider,
)


def test_date_ranges_observed_vs_prior_window():
    baseline, observed = _date_ranges(7)
    assert observed == ("7daysAgo", "yesterday")
    assert baseline == ("14daysAgo", "8daysAgo")


def test_date_ranges_guards_nonpositive_window():
    _, observed = _date_ranges(0)
    assert observed == ("28daysAgo", "yesterday")


def test_factory_falls_back_to_stub_without_credentials():
    from agentic_marketing import config

    config.get_settings.cache_clear()
    assert isinstance(make_metrics_provider(), StubMetricsProvider)


def test_ga4_defers_unsupported_metric_to_fallback():
    # Unsupported metric (pipeline) -> fallback, never builds a client.
    ga4 = GA4MetricsProvider(
        property_id="123",
        credentials_path="/nonexistent.json",
        fallback=StubMetricsProvider({("t", "pipeline"): (10.0, 20.0)}),
    )
    assert ga4.fetch("t", "pipeline", 14) == (10.0, 20.0)


def test_ga4_defers_when_no_property_for_tenant():
    # Supported metric but no property resolved -> fallback, no client.
    ga4 = GA4MetricsProvider(
        property_id="",
        credentials_path="/nonexistent.json",
        fallback=StubMetricsProvider({("t", "organic_sessions"): (100.0, 130.0)}),
    )
    assert ga4.fetch("t", "organic_sessions", 14) == (100.0, 130.0)


def test_ga4_resolves_per_tenant_property():
    ga4 = GA4MetricsProvider(property_for=lambda tid: "999" if tid == "acme" else "")
    assert ga4._property("acme") == "999"
    assert ga4._property("other") == ""  # falls through to (empty) default
