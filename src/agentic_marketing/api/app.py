from __future__ import annotations

from fastapi import FastAPI, HTTPException
from langgraph.types import Command
from pydantic import BaseModel

from ..agents.analytics import AnalyticsAgent
from ..memory.store import MemoryStore
from ..models import ApprovalDecision, Brief
from ..orchestrator.cmo_agent import Orchestrator
from ..runtime.graph import build_graph
from ..runtime.ledger import OutcomeLedger
from ..runtime.measurement import MeasurementService

app = FastAPI(title="Agentic Marketing - Approval Inbox (Phase 1)")

# Shared per-process services. Multi-tenant isolation is enforced *inside* these
# (memory scoping, ledger tenant keys), not by running separate instances.
_memory = MemoryStore.create()
_ledger = OutcomeLedger()
_analytics = AnalyticsAgent(_memory)
_measurement = MeasurementService(_ledger, _analytics, _memory)
_orchestrator = Orchestrator()
_graph = build_graph(memory=_memory, ledger=_ledger)


class StartBrief(BaseModel):
    tenant_id: str
    goal: str


@app.post("/briefs")
def start_brief(body: StartBrief) -> dict:
    """Kick off a brief. Runs until the human-approval interrupt, then returns
    the draft + proposed actions awaiting a decision."""
    brief = Brief(tenant_id=body.tenant_id, goal=body.goal)
    cfg = {"configurable": {"thread_id": brief.id}}
    state = _graph.invoke(
        {"tenant_id": brief.tenant_id, "brief": brief.model_dump(mode="json")}, cfg
    )
    awaiting = bool(_graph.get_state(cfg).next)  # paused at the interrupt
    return {
        "brief_id": brief.id,
        "draft": state.get("draft"),
        "proposed_actions": state.get("proposed_actions", []),
        "awaiting_approval": awaiting,
    }


@app.post("/briefs/{brief_id}/decision")
def submit_decision(brief_id: str, decision: ApprovalDecision) -> dict:
    """Resume a paused brief with the human's verdict."""
    cfg = {"configurable": {"thread_id": brief_id}}
    if not _graph.get_state(cfg).next:
        raise HTTPException(status_code=409, detail="No pending approval for this brief")
    state = _graph.invoke(Command(resume=decision.model_dump(mode="json")), cfg)
    return {"brief_id": brief_id, "result": state.get("result")}


class MeasureBody(BaseModel):
    baseline: float | None = None
    observed: float | None = None


@app.post("/briefs/{brief_id}/measure")
def measure(brief_id: str, body: MeasureBody | None = None) -> dict:
    """Measure a shipped brief's outcome and reflect the lesson into memory.

    Pass ``{baseline, observed}`` to inject metrics (demo/offline); omit to use
    the configured provider.
    """
    injected = None
    if body and body.baseline is not None and body.observed is not None:
        injected = (body.baseline, body.observed)
    reports = _measurement.measure_brief(brief_id, injected=injected)
    if not reports:
        raise HTTPException(status_code=404, detail="No pending shipped actions for this brief")
    return {"brief_id": brief_id, "outcomes": [r.model_dump(mode="json") for r in reports]}


@app.get("/tenants/{tenant_id}/report")
def tenant_report(tenant_id: str) -> dict:
    return _orchestrator.report(tenant_id, _ledger)


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}
