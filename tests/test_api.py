"""API read-surface tests backing the operator console. Offline (TestClient)."""

from __future__ import annotations

import pytest

pytest.importorskip("langgraph")

from fastapi.testclient import TestClient  # noqa: E402

from agentic_marketing.api.app import app  # noqa: E402

client = TestClient(app)


def _start(tenant: str, goal: str = "best crm for startups") -> dict:
    r = client.post("/briefs", json={"tenant_id": tenant, "goal": goal})
    assert r.status_code == 200
    return r.json()


def _approvals(tenant: str) -> list[dict]:
    return client.get("/approvals", params={"tenant_id": tenant}).json()["approvals"]


def test_brief_lifecycle_status_transitions():
    d = _start("acme_life")
    bid = d["brief_id"]
    assert d["awaiting_approval"] is True

    # Shows in the inbox, detail is awaiting.
    assert any(a["brief_id"] == bid for a in _approvals("acme_life"))
    assert client.get(f"/briefs/{bid}").json()["status"] == "awaiting_approval"

    # Approve -> shipped, and it leaves the inbox.
    act = d["proposed_actions"][0]["id"]
    client.post(f"/briefs/{bid}/decision", json={"action_id": act, "decision": "approve"})
    assert client.get(f"/briefs/{bid}").json()["status"] == "shipped"
    assert all(a["brief_id"] != bid for a in _approvals("acme_life"))

    # Measure -> measured + outcomes recorded on the record.
    m = client.post(f"/briefs/{bid}/measure", json={"baseline": 100, "observed": 150}).json()
    assert m["outcomes"][0]["verdict"] == "win"
    detail = client.get(f"/briefs/{bid}").json()
    assert detail["status"] == "measured"
    assert len(detail["outcomes"]) == 1


def test_tenant_isolation_in_listing():
    _start("iso_x", "x goal")
    _start("iso_y", "y goal")
    bx = client.get("/briefs", params={"tenant_id": "iso_x"}).json()["briefs"]
    assert bx and all(b["tenant_id"] == "iso_x" for b in bx)
    tenants = client.get("/tenants").json()["tenants"]
    assert "iso_x" in tenants and "iso_y" in tenants


def test_system_health_shape_and_counts():
    _start("health_t")
    h = client.get("/system/health", params={"tenant_id": "health_t"}).json()
    for key in ("api", "llm_enabled", "memory_backend", "checkpointer", "connectors", "agents", "counts"):
        assert key in h
    assert h["api"] == "ok"
    assert h["counts"]["pending_approvals"] >= 1
    assert any(c["name"] == "google_search_console" for c in h["connectors"])
    assert {a["role"] for a in h["agents"]} >= {"content_seo", "performance", "analytics", "creative"}


def test_unknown_brief_404():
    assert client.get("/briefs/does-not-exist").status_code == 404
