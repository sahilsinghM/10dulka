from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langgraph.types import Command
from pydantic import BaseModel

from ..agents.analytics import AnalyticsAgent
from ..config import get_settings
from ..memory.store import MemoryStore
from ..models import ApprovalDecision, Brief
from ..orchestrator.cmo_agent import Orchestrator
from ..runtime.graph import build_graph
from ..runtime.ledger import OutcomeLedger
from ..runtime.measurement import MeasurementService
from ..runtime.registry import BriefRegistry
from ..tools.mcp import ConnectorRegistry

app = FastAPI(title="Agentic Marketing - Operator Console API")

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Shared per-process services. Multi-tenant isolation is enforced *inside* these
# (memory scoping, ledger + registry tenant keys), not by separate instances.
_memory = MemoryStore.create()
_ledger = OutcomeLedger()
_registry = BriefRegistry()
_connectors = ConnectorRegistry()
_analytics = AnalyticsAgent(_memory)
_measurement = MeasurementService(_ledger, _analytics, _memory)
_orchestrator = Orchestrator()
_graph = build_graph(memory=_memory, ledger=_ledger)


# ---- Write endpoints (drive the runtime) -----------------------------------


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
    _registry.upsert(
        brief.id,
        brief.tenant_id,
        brief.goal,
        "awaiting_approval" if awaiting else "shipped",
        draft=state.get("draft"),
        proposed_actions=state.get("proposed_actions", []),
    )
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
    result = state.get("result") or {}
    _registry.set_status(brief_id, "shipped" if result.get("decision") == "approve" else "rejected")
    return {"brief_id": brief_id, "result": result}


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
    outcomes = [r.model_dump(mode="json") for r in reports]
    _registry.set_status(brief_id, "measured", outcomes=outcomes)
    return {"brief_id": brief_id, "outcomes": outcomes}


# ---- Read endpoints (back the UI) ------------------------------------------


@app.get("/tenants")
def list_tenants() -> dict:
    return {"tenants": _registry.tenants()}


@app.get("/briefs")
def list_briefs(tenant_id: str | None = None, status: str | None = None) -> dict:
    return {"briefs": [r.summary() for r in _registry.list(tenant_id, status)]}


@app.get("/briefs/{brief_id}")
def get_brief(brief_id: str) -> dict:
    rec = _registry.get(brief_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Unknown brief")
    return rec.detail()


@app.get("/approvals")
def list_approvals(tenant_id: str | None = None) -> dict:
    return {"approvals": [r.detail() for r in _registry.list(tenant_id, "awaiting_approval")]}


@app.get("/system/health")
def system_health(tenant_id: str | None = None) -> dict:
    briefs = _registry.list(tenant_id)

    def count(status: str) -> int:
        return sum(1 for r in briefs if r.status == status)

    return {
        "api": "ok",
        "llm_enabled": _settings.llm_enabled,
        "memory_backend": _memory.backend,
        "checkpointer": "postgres" if _settings.database_url else "in-memory",
        "connectors": [
            {
                "name": c.name,
                "transport": c.transport,
                "scopes": c.scopes,
                "status": "configured (stub)",
            }
            for c in _connectors.list()
        ],
        "agents": [
            {"role": "content_seo", "kind": "vertical"},
            {"role": "performance", "kind": "vertical"},
            {"role": "analytics", "kind": "horizontal"},
            {"role": "creative", "kind": "horizontal"},
        ],
        "counts": {
            "in_flight": count("awaiting_approval"),
            "pending_approvals": count("awaiting_approval"),
            "shipped": count("shipped") + count("measured"),
            "measured": count("measured"),
            "pending_measurement": len(_ledger.pending(tenant_id)),
        },
        "roi": _orchestrator.report(tenant_id, _ledger) if tenant_id else None,
    }


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}
