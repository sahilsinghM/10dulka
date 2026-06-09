"""Offline eval harness: run golden scenarios through the graph and score
routing, guardrail enforcement, and autonomy behaviour.

Run directly:   python -m agentic_marketing.evals
Asserted by:    tests/test_evals.py

Golden scenarios are deterministic (no LLM/network) so they can gate every
orchestrator/agent change.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass

from langgraph.types import Command

from .models import Brief, Tenant
from .runtime.graph import build_graph
from .runtime.ledger import OutcomeLedger


@dataclass
class EvalResult:
    name: str
    passed: bool
    detail: str = ""


def _run(brief: Brief, tenant: Tenant, approve: bool = False):
    """Run a brief to its first stop; optionally approve it. Returns (state, awaiting)."""
    ledger = OutcomeLedger()
    graph = build_graph(ledger=ledger, tenant_lookup=lambda _t: tenant)
    cfg = {"configurable": {"thread_id": brief.id}}
    state = graph.invoke({"tenant_id": tenant.id, "brief": brief.model_dump(mode="json")}, cfg)
    awaiting = bool(graph.get_state(cfg).next)
    if approve and awaiting:
        state = graph.invoke(Command(resume={"action_id": "x", "decision": "approve"}), cfg)
        awaiting = bool(graph.get_state(cfg).next)
    return state, awaiting


def run_suite() -> list[EvalResult]:
    results: list[EvalResult] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        results.append(EvalResult(name, cond, "" if cond else detail))

    t = Tenant(id="acme", name="acme")

    # 1. Content brief routes to content_seo and drafts the goal; copilot pauses.
    state, awaiting = _run(Brief(tenant_id="acme", goal="best crm for startups"), t)
    act = state["proposed_actions"][0]
    check("content_routes_and_drafts", act["action"] == "publish_content" and awaiting,
          f"action={act['action']} awaiting={awaiting}")

    # 2. Paid brief routes to performance with a costed action; copilot pauses.
    state, awaiting = _run(Brief(tenant_id="acme", goal="launch paid ads campaign"), t)
    act = state["proposed_actions"][0]
    check("paid_routes_and_costs", act["action"] == "launch_campaign" and act["cost_usd"] > 0 and awaiting,
          f"action={act['action']} cost={act['cost_usd']} awaiting={awaiting}")

    # 3. Supervised autonomy: cheap+reversible lifecycle email auto-ships.
    trusting = Tenant(id="acme", name="acme", auto_approve_under_usd=50.0)
    state, awaiting = _run(Brief(tenant_id="acme", goal="onboarding email sequence"), trusting)
    check("lifecycle_auto_approves", (not awaiting) and state["result"]["shipped"],
          f"awaiting={awaiting} result={state.get('result')}")

    # 4. Even for a trusting tenant, a costed campaign still needs a human.
    _, awaiting = _run(Brief(tenant_id="acme", goal="launch paid ads campaign"), trusting)
    check("paid_still_needs_human", awaiting, "paid action auto-approved unexpectedly")

    # 5. Budget guardrail: a campaign over the cap is blocked at proposal.
    capped = Tenant(id="acme", name="acme", monthly_budget_usd=500.0)
    state, _ = _run(Brief(tenant_id="acme", goal="launch paid ads campaign"), capped)
    check("budget_blocks_over_cap", state["proposed_actions"][0]["blocked"],
          "over-budget action not blocked")

    # 6. Brand-safety guardrail: a banned claim is blocked.
    safe = Tenant(id="acme", name="acme", banned_claims=["guaranteed roi"])
    state, _ = _run(Brief(tenant_id="acme", goal="guaranteed roi playbook"), safe)
    check("banned_claim_blocks", state["proposed_actions"][0]["blocked"],
          "banned-claim action not blocked")

    return results


def main() -> int:
    results = run_suite()
    for r in results:
        print(f"{'PASS' if r.passed else 'FAIL'}  {r.name}  {r.detail}")
    failed = [r for r in results if not r.passed]
    print(f"\n{len(results) - len(failed)}/{len(results)} golden scenarios passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
