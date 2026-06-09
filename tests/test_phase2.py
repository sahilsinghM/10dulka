"""Phase 2 tests: second vertical (Performance) + Creative service + orchestrator
arbitration (shared budget, brand voice). Offline."""

from __future__ import annotations

import pytest

from agentic_marketing.agents.content_seo import ContentSeoAgent
from agentic_marketing.agents.creative import CreativeStudio
from agentic_marketing.agents.performance import PerformanceAgent
from agentic_marketing.memory.store import MemoryStore
from agentic_marketing.models import Brief, Tenant
from agentic_marketing.orchestrator.cmo_agent import Orchestrator


def test_orchestrator_routes_to_vertical():
    o = Orchestrator()
    assert o.route(Brief(tenant_id="t", goal="best crm for startups")) == "content_seo"
    assert o.route(Brief(tenant_id="t", goal="launch a paid ads campaign")) == "performance"
    assert o.route(Brief(tenant_id="t", goal="grow", channel="google_ads")) == "performance"


def test_creative_produces_branded_variants():
    studio = CreativeStudio()
    variants = studio.produce(Brief(tenant_id="t", goal="acme crm"), brand_voice="bold", n=3)
    assert len(variants) == 3
    assert all(isinstance(v, str) for v in variants)
    assert any("bold" in v for v in variants)


def test_performance_agent_proposes_paid_action_with_creative():
    res = PerformanceAgent(MemoryStore()).run(
        Brief(tenant_id="t", goal="launch ads", channel="meta_ads"), brand_voice="bold"
    )
    assert res.role == "performance"
    action = res.proposed_actions[0]
    assert action.action == "launch_campaign"
    assert action.cost_usd > 0
    assert action.success_metric == "pipeline"
    assert action.payload["channel"] == "meta_ads"
    assert len(action.payload["creative_variants"]) == 3


def test_budget_arbitration_blocks_over_remaining():
    o = Orchestrator()
    tenant = Tenant(id="t", name="t", monthly_budget_usd=1500.0)
    agent = PerformanceAgent(MemoryStore())

    # $1000 ask with $1000 already committed -> only $500 left -> blocked.
    blocked = o.arbitrate_budget(
        agent.run(Brief(tenant_id="t", goal="launch ads")).proposed_actions,
        tenant,
        committed_spend=1000.0,
    )
    assert blocked[0].blocked
    assert any("remaining budget" in r for r in blocked[0].block_reasons)

    # Same ask with nothing committed -> within budget -> allowed.
    ok = o.arbitrate_budget(
        agent.run(Brief(tenant_id="t", goal="launch ads")).proposed_actions,
        tenant,
        committed_spend=0.0,
    )
    assert not ok[0].blocked


def test_brand_voice_flows_into_draft():
    res = ContentSeoAgent(MemoryStore()).run(Brief(tenant_id="t", goal="acme"), brand_voice="playful")
    assert "playful" in res.draft


def test_full_performance_loop_with_shared_budget():
    pytest.importorskip("langgraph")
    from langgraph.types import Command

    from agentic_marketing.runtime.graph import build_graph
    from agentic_marketing.runtime.ledger import OutcomeLedger

    ledger = OutcomeLedger()
    tenant = Tenant(id="t", name="t", monthly_budget_usd=1500.0, brand_voice="bold")
    graph = build_graph(ledger=ledger, tenant_lookup=lambda _tid: tenant)

    # Brief 1: routed to performance, within budget -> approve -> $1000 committed.
    b1 = Brief(tenant_id="t", goal="launch paid ads campaign")
    cfg1 = {"configurable": {"thread_id": b1.id}}
    s1 = graph.invoke({"tenant_id": "t", "brief": b1.model_dump(mode="json")}, cfg1)
    assert s1["proposed_actions"][0]["action"] == "launch_campaign"
    assert s1["proposed_actions"][0]["blocked"] is False
    graph.invoke(Command(resume={"action_id": "x", "decision": "approve"}), cfg1)
    assert ledger.committed_spend("t") == 1000.0

    # Brief 2: another campaign would exceed the remaining $500 -> blocked at proposal.
    b2 = Brief(tenant_id="t", goal="another paid ads campaign")
    cfg2 = {"configurable": {"thread_id": b2.id}}
    s2 = graph.invoke({"tenant_id": "t", "brief": b2.model_dump(mode="json")}, cfg2)
    assert s2["proposed_actions"][0]["blocked"] is True
