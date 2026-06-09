"""Regression tests for Codex review fixes on PR #2:
- a guardrail-blocked action never ships, even on a human approve;
- operator edits are applied to the action that ships.
Offline."""

from __future__ import annotations

import pytest

from agentic_marketing.models import Brief, Tenant


def test_blocked_action_not_shipped_even_if_approved():
    pytest.importorskip("langgraph")
    from langgraph.types import Command

    from agentic_marketing.runtime.graph import build_graph
    from agentic_marketing.runtime.ledger import OutcomeLedger

    ledger = OutcomeLedger()
    # Paid campaign costs $1000 but the cap is $500 -> blocked at proposal.
    capped = Tenant(id="t", name="t", monthly_budget_usd=500.0)
    graph = build_graph(ledger=ledger, tenant_lookup=lambda _t: capped)

    b = Brief(tenant_id="t", goal="launch paid ads campaign")
    cfg = {"configurable": {"thread_id": b.id}}
    s = graph.invoke({"tenant_id": "t", "brief": b.model_dump(mode="json")}, cfg)
    assert s["proposed_actions"][0]["blocked"] is True

    # A human approves anyway -> still must not ship or commit spend.
    out = graph.invoke(Command(resume={"action_id": "x", "decision": "approve"}), cfg)
    assert out["result"]["shipped"] is False
    assert ledger.committed_spend("t") == 0.0
    assert ledger.for_brief(b.id) == []


def test_edited_payload_applied_to_shipped_action():
    pytest.importorskip("langgraph")
    from langgraph.types import Command

    from agentic_marketing.runtime.graph import build_graph
    from agentic_marketing.runtime.ledger import OutcomeLedger

    ledger = OutcomeLedger()
    graph = build_graph(ledger=ledger)  # default tenant, content brief -> not blocked

    b = Brief(tenant_id="t", goal="best crm for startups")
    cfg = {"configurable": {"thread_id": b.id}}
    s = graph.invoke({"tenant_id": "t", "brief": b.model_dump(mode="json")}, cfg)
    action_id = s["proposed_actions"][0]["id"]

    out = graph.invoke(
        Command(
            resume={
                "action_id": action_id,
                "decision": "approve",
                "edited_payload": {"body": "EDITED BODY"},
            }
        ),
        cfg,
    )
    assert out["result"]["shipped"] is True
    entry = ledger.for_brief(b.id)[0]
    assert entry.action.payload["body"] == "EDITED BODY"
