from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from ..agents.content_seo import ContentSeoAgent
from ..agents.creative import CreativeStudio
from ..agents.lifecycle import LifecycleAgent
from ..agents.performance import PerformanceAgent
from ..governance.guardrails import apply_guardrails, requires_human_approval
from ..memory.store import MemoryStore
from ..models import Brief, Decision, ProposedAction, Tenant
from ..orchestrator.cmo_agent import Orchestrator
from .audit import AuditLog
from .checkpointer import make_checkpointer
from .ledger import OutcomeLedger
from .state import CampaignState

TenantLookup = Callable[[str], Tenant]


def build_graph(
    memory: MemoryStore | None = None,
    tenant_lookup: TenantLookup | None = None,
    checkpointer: Any | None = None,
    ledger: OutcomeLedger | None = None,
    audit: AuditLog | None = None,
):
    """Wire the Phase 0 orchestration graph:

        orchestrate -> run_agent -> approval_gate -[interrupt]- -> finalize

    ``approval_gate`` pauses with ``interrupt()`` whenever an action needs a
    human; the checkpointer persists state so the run resumes when the decision
    arrives (seconds or days later). ``finalize`` writes a reflection to memory
    so outcomes compound.
    """
    memory = memory or MemoryStore.create()
    orchestrator = Orchestrator()
    creative = CreativeStudio(memory)
    agents = {
        "content_seo": ContentSeoAgent(memory),
        "performance": PerformanceAgent(memory, creative),
        "lifecycle": LifecycleAgent(memory),
    }
    tenant_lookup = tenant_lookup or (lambda tid: Tenant(id=tid, name=tid))

    def orchestrate(state: CampaignState) -> CampaignState:
        brief = Brief(**state["brief"])
        return {"route": orchestrator.route(brief)}

    def run_agent(state: CampaignState) -> CampaignState:
        brief = Brief(**state["brief"])
        tenant = tenant_lookup(brief.tenant_id)
        result = agents[state["route"]].run(brief, tenant.brand_voice)
        actions = [apply_guardrails(a, tenant) for a in result.proposed_actions]
        # Orchestrator arbitrates shared budget across competing briefs.
        committed = ledger.committed_spend(brief.tenant_id) if ledger is not None else 0.0
        actions = orchestrator.arbitrate_budget(actions, tenant, committed)
        if audit is not None:
            for a in actions:
                audit.record(
                    brief.tenant_id, brief.id, "proposed",
                    action_id=a.id, role=a.role, action=a.action,
                    cost_usd=a.cost_usd, blocked=a.blocked, block_reasons=a.block_reasons,
                )
        return {
            "draft": result.draft,
            "proposed_actions": [a.model_dump(mode="json") for a in actions],
        }

    def approval_gate(state: CampaignState) -> CampaignState:
        brief = Brief(**state["brief"])
        tenant = tenant_lookup(brief.tenant_id)
        actions = [ProposedAction(**a) for a in state.get("proposed_actions", [])]
        if any(requires_human_approval(a, tenant) for a in actions):
            # Pause here. Resume with Command(resume=<ApprovalDecision dict>).
            decision = interrupt({"proposed_actions": state.get("proposed_actions", [])})
            return {"approval": decision}
        return {"approval": {"decision": Decision.approve.value, "auto": True}}

    def finalize(state: CampaignState) -> CampaignState:
        brief = Brief(**state["brief"])
        approval = state.get("approval") or {}
        decision = approval.get("decision", Decision.reject.value)
        edited_payload = approval.get("edited_payload")
        edited_action_id = approval.get("action_id")

        actions = [ProposedAction(**raw) for raw in state.get("proposed_actions", [])]
        # A guardrail-blocked action must never ship, even on a human approve.
        shippable = (
            [a for a in actions if not a.blocked]
            if decision == Decision.approve.value
            else []
        )
        shipped = bool(shippable)

        memory.remember(
            brief.tenant_id,
            f"Brief '{brief.goal}' -> decision={decision}, shipped={shipped}.",
            role=state.get("route"),
            metadata={"brief_id": brief.id, "decision": decision, "shipped": shipped},
        )

        # Shipped -> enqueue for later measurement (the rich lesson is written
        # by the MeasurementService once the metric window is observed).
        if ledger is not None:
            now = datetime.now(timezone.utc)
            for action in shippable:
                # Honour operator edits on the action that actually ships.
                if edited_payload and action.id == edited_action_id:
                    action.payload = {**action.payload, **edited_payload}
                ledger.enqueue(action, now + timedelta(days=action.measure_after_days))

        if audit is not None:
            audit.record(
                brief.tenant_id, brief.id, "decision",
                decision=decision,
                actor="system" if approval.get("auto") else "human",
                shipped=shipped,
                blocked_skipped=[
                    a.id for a in actions
                    if a.blocked and decision == Decision.approve.value
                ],
            )
        return {"result": {"decision": decision, "shipped": shipped}}

    g = StateGraph(CampaignState)
    g.add_node("orchestrate", orchestrate)
    g.add_node("run_agent", run_agent)
    g.add_node("approval_gate", approval_gate)
    g.add_node("finalize", finalize)
    g.add_edge(START, "orchestrate")
    g.add_edge("orchestrate", "run_agent")
    g.add_edge("run_agent", "approval_gate")
    g.add_edge("approval_gate", "finalize")
    g.add_edge("finalize", END)

    return g.compile(checkpointer=checkpointer or make_checkpointer())
