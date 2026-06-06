"""Phase 0 smoke tests. The pure-logic tests run offline; the graph test skips
if langgraph isn't installed."""

from __future__ import annotations

import pytest

from agentic_marketing.agents.content_seo import ContentSeoAgent
from agentic_marketing.governance.guardrails import apply_guardrails, requires_human_approval
from agentic_marketing.memory.store import MemoryStore
from agentic_marketing.models import Brief, ProposedAction, Reversibility, Tenant


def _action(**kw) -> ProposedAction:
    base = dict(
        tenant_id="t1",
        brief_id="b1",
        role="content_seo",
        action="publish_content",
        summary="Publish SEO article",
        rationale="r",
        projected_impact="i",
    )
    base.update(kw)
    return ProposedAction(**base)


def test_guardrails_block_banned_claim():
    tenant = Tenant(id="t1", name="t1", banned_claims=["guaranteed roi"])
    action = _action(payload={"body": "Get guaranteed ROI today"})
    apply_guardrails(action, tenant)
    assert action.blocked
    assert any("banned claim" in r for r in action.block_reasons)


def test_guardrails_block_over_budget():
    tenant = Tenant(id="t1", name="t1", monthly_budget_usd=100.0)
    action = _action(cost_usd=250.0)
    apply_guardrails(action, tenant)
    assert action.blocked


def test_copilot_requires_approval_by_default():
    # Copilot default: review everything, even cheap reversible actions.
    tenant = Tenant(id="t1", name="t1")  # auto_approve_under_usd = 0
    action = _action(cost_usd=0.0, reversibility=Reversibility.reversible)
    assert requires_human_approval(action, tenant) is True

    # Supervised autonomy: opt into a threshold -> cheap reversible auto-approves.
    trusting = Tenant(id="t1", name="t1", auto_approve_under_usd=50.0)
    assert requires_human_approval(action, trusting) is False
    over = _action(cost_usd=100.0, reversibility=Reversibility.reversible)
    assert requires_human_approval(over, trusting) is True
    risky = _action(cost_usd=0.0, reversibility=Reversibility.irreversible)
    assert requires_human_approval(risky, trusting) is True


def test_content_agent_produces_proposed_action_offline():
    agent = ContentSeoAgent(MemoryStore())  # no Mem0/LLM -> stub path
    result = agent.run(Brief(tenant_id="t1", goal="best crm for startups"))
    assert result.role == "content_seo"
    assert len(result.proposed_actions) == 1
    assert "best crm for startups" in result.draft


def test_memory_is_tenant_scoped():
    mem = MemoryStore()
    mem.remember("t1", "t1 secret", role="content_seo")
    mem.remember("t2", "t2 secret", role="content_seo")
    t1 = mem.recall("t1", "secret", role="content_seo")
    assert t1 and all("t2 secret" not in str(item) for item in t1)


def test_graph_hitl_loop_end_to_end():
    pytest.importorskip("langgraph")
    from langgraph.types import Command

    from agentic_marketing.runtime.graph import build_graph

    graph = build_graph()
    brief = Brief(tenant_id="t1", goal="best crm for startups")
    cfg = {"configurable": {"thread_id": brief.id}}

    first = graph.invoke({"tenant_id": "t1", "brief": brief.model_dump(mode="json")}, cfg)
    # Copilot default pauses for approval; draft is already available.
    assert "best crm for startups" in first["draft"]
    assert graph.get_state(cfg).next, "expected the graph to interrupt for approval"

    # Human approves -> graph resumes and ships.
    state = graph.invoke(Command(resume={"action_id": "x", "decision": "approve"}), cfg)
    assert state["result"]["decision"] == "approve"
    assert state["result"]["shipped"] is True
