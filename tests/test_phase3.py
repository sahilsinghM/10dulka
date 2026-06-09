"""Phase 3 tests: breadth (Lifecycle), supervised autonomy, audit log, tenant
config, and the eval harness. Offline."""

from __future__ import annotations

import pytest

from agentic_marketing.agents.lifecycle import LifecycleAgent
from agentic_marketing.memory.store import MemoryStore
from agentic_marketing.models import Brief, Reversibility, Tenant
from agentic_marketing.orchestrator.cmo_agent import Orchestrator
from agentic_marketing.runtime.tenants import TenantStore


def test_routes_to_lifecycle():
    o = Orchestrator()
    assert o.route(Brief(tenant_id="t", goal="onboarding email sequence")) == "lifecycle"
    assert o.route(Brief(tenant_id="t", goal="win-back churned users")) == "lifecycle"


def test_lifecycle_proposes_cheap_reversible_email():
    res = LifecycleAgent(MemoryStore()).run(
        Brief(tenant_id="t", goal="activate trial users"), brand_voice="warm"
    )
    action = res.proposed_actions[0]
    assert action.action == "send_lifecycle_email"
    assert action.cost_usd == 0.0
    assert action.reversibility == Reversibility.reversible
    assert action.success_metric == "activation_rate"
    assert "warm" in res.draft


def test_tenant_store_upsert_and_defaults():
    store = TenantStore()
    assert store.get("unknown").auto_approve_under_usd == 0.0  # safe default
    t = store.upsert("acme", auto_approve_under_usd=50.0, brand_voice="bold")
    assert t.auto_approve_under_usd == 50.0 and t.brand_voice == "bold"
    # Partial update keeps prior values.
    t2 = store.upsert("acme", monthly_budget_usd=1000.0)
    assert t2.brand_voice == "bold" and t2.monthly_budget_usd == 1000.0


def test_supervised_autonomy_and_audit():
    pytest.importorskip("langgraph")
    from agentic_marketing.runtime.audit import AuditLog
    from agentic_marketing.runtime.graph import build_graph
    from agentic_marketing.runtime.ledger import OutcomeLedger

    audit = AuditLog()
    ledger = OutcomeLedger()
    trusting = Tenant(id="t", name="t", auto_approve_under_usd=50.0, brand_voice="bold")
    graph = build_graph(ledger=ledger, audit=audit, tenant_lookup=lambda _t: trusting)

    # Lifecycle email ($0, reversible) auto-ships without a human.
    b = Brief(tenant_id="t", goal="onboarding email sequence")
    cfg = {"configurable": {"thread_id": b.id}}
    state = graph.invoke({"tenant_id": "t", "brief": b.model_dump(mode="json")}, cfg)
    assert not graph.get_state(cfg).next  # no interrupt
    assert state["result"]["shipped"] is True

    events = audit.query(tenant_id="t", brief_id=b.id)
    kinds = {e["event"] for e in events}
    assert {"proposed", "decision"} <= kinds
    decision = next(e for e in events if e["event"] == "decision")
    assert decision["detail"]["actor"] == "system"  # auto-approved


def test_paid_still_requires_human_for_trusting_tenant():
    pytest.importorskip("langgraph")
    from agentic_marketing.runtime.graph import build_graph
    from agentic_marketing.runtime.ledger import OutcomeLedger

    trusting = Tenant(id="t", name="t", auto_approve_under_usd=50.0)
    graph = build_graph(ledger=OutcomeLedger(), tenant_lookup=lambda _t: trusting)
    b = Brief(tenant_id="t", goal="launch paid ads campaign")
    cfg = {"configurable": {"thread_id": b.id}}
    graph.invoke({"tenant_id": "t", "brief": b.model_dump(mode="json")}, cfg)
    assert graph.get_state(cfg).next  # costed + not reversible -> human required


def test_eval_suite_passes():
    pytest.importorskip("langgraph")
    from agentic_marketing.evals import run_suite

    results = run_suite()
    failed = [r for r in results if not r.passed]
    assert not failed, "; ".join(f"{r.name}: {r.detail}" for r in failed)
    assert len(results) >= 6
