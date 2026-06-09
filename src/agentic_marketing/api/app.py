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
from ..runtime.audit import AuditLog
from ..runtime.graph import build_graph
from ..runtime.ledger import OutcomeLedger
from ..runtime.measurement import MeasurementService
from ..runtime.registry import BriefRegistry
from ..runtime.tenants import TenantStore
from ..tools.mcp import ConnectorRegistry
from ..tools.metrics import make_metrics_provider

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
_tenants = TenantStore()
_audit = AuditLog()
# Real GA4 metrics when configured (per-tenant property), else deterministic stub.
_metrics = make_metrics_provider(property_for=lambda tid: _tenants.get(tid).ga4_property_id)
_analytics = AnalyticsAgent(_memory, provider=_metrics)
_measurement = MeasurementService(_ledger, _analytics, _memory, audit=_audit)
_orchestrator = Orchestrator()
_graph = build_graph(memory=_memory, ledger=_ledger, tenant_lookup=_tenants.get, audit=_audit)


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
    # "shipped" is only true if something actually shipped (a blocked action,
    # even when approved, does not), so trust the result flag, not the verb.
    _registry.set_status(brief_id, "shipped" if result.get("shipped") else "rejected")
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
    return {"tenants": sorted(set(_registry.tenants()) | set(_tenants.ids()))}


class TenantConfig(BaseModel):
    brand_voice: str | None = None
    monthly_budget_usd: float | None = None
    auto_approve_under_usd: float | None = None
    banned_claims: list[str] | None = None
    ga4_property_id: str | None = None


def _tenant_config_dict(t) -> dict:
    return {
        "tenant_id": t.id,
        "brand_voice": t.brand_voice,
        "monthly_budget_usd": t.monthly_budget_usd,
        "auto_approve_under_usd": t.auto_approve_under_usd,
        "banned_claims": t.banned_claims,
        "ga4_property_id": t.ga4_property_id,
    }


@app.get("/tenants/{tenant_id}/config")
def get_tenant_config(tenant_id: str) -> dict:
    return _tenant_config_dict(_tenants.get(tenant_id))


@app.put("/tenants/{tenant_id}/config")
def set_tenant_config(tenant_id: str, cfg: TenantConfig) -> dict:
    """Set per-tenant governance: budget cap, autonomy threshold (raise above 0 to
    auto-approve cheap/reversible/unblocked actions), brand voice, banned claims."""
    return _tenant_config_dict(_tenants.upsert(tenant_id, **cfg.model_dump(exclude_none=True)))


@app.get("/audit")
def audit_log(tenant_id: str | None = None, brief_id: str | None = None) -> dict:
    return {"events": _audit.query(tenant_id=tenant_id, brief_id=brief_id)}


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

    autonomy = None
    if tenant_id:
        t = _tenants.get(tenant_id)
        committed = _ledger.committed_spend(tenant_id)
        autonomy = {
            "auto_approve_under_usd": t.auto_approve_under_usd,
            "monthly_budget_usd": t.monthly_budget_usd,
            "committed_spend": committed,
            "remaining_budget": (t.monthly_budget_usd - committed)
            if t.monthly_budget_usd
            else None,
            "brand_voice_set": bool(t.brand_voice),
        }

    return {
        "api": "ok",
        "llm_enabled": _settings.llm_enabled,
        "memory_backend": _memory.backend,
        "checkpointer": "postgres" if _settings.database_url else "in-memory",
        "metrics_provider": "ga4" if _settings.ga4_enabled else "stub",
        "connectors": [
            {
                "name": c.name,
                "transport": c.transport,
                "scopes": c.scopes,
                "status": "live" if (c.name == "ga4" and _settings.ga4_enabled) else "stub",
            }
            for c in _connectors.list()
        ],
        "agents": [
            {"role": "content_seo", "kind": "vertical"},
            {"role": "performance", "kind": "vertical"},
            {"role": "lifecycle", "kind": "vertical"},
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
        "autonomy": autonomy,
    }


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}
