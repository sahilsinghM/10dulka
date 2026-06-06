from __future__ import annotations

from fastapi import FastAPI, HTTPException
from langgraph.types import Command
from pydantic import BaseModel

from ..models import ApprovalDecision, Brief
from ..runtime.graph import build_graph

app = FastAPI(title="Agentic Marketing - Approval Inbox (Phase 0)")
_graph = build_graph()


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


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}
