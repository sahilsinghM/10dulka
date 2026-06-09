from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class Tenant(BaseModel):
    """A customer of the SaaS. Carries the per-tenant guardrail config."""

    id: str
    name: str
    monthly_budget_usd: float = 0.0           # 0 = no cap configured
    brand_voice: str = ""                     # shared brand voice both verticals read
    ga4_property_id: str = ""                  # tenant's GA4 property for live metrics
    banned_claims: list[str] = Field(default_factory=list)
    # Copilot default: 0 means every action needs human approval. Raising this
    # (with reversibility checks) is how you graduate to supervised autonomy.
    auto_approve_under_usd: float = 0.0


class Brief(BaseModel):
    """A unit of marketing work routed to exactly one sub-agent (MECE)."""

    id: str = Field(default_factory=lambda: _id("brief"))
    tenant_id: str
    goal: str
    channel: str | None = None
    created_at: datetime = Field(default_factory=_now)


class Reversibility(str, Enum):
    reversible = "reversible"
    partially_reversible = "partially_reversible"
    irreversible = "irreversible"


class ProposedAction(BaseModel):
    """An outward action an agent wants to take. Nothing ships until approved."""

    id: str = Field(default_factory=lambda: _id("act"))
    tenant_id: str
    brief_id: str
    role: str                                  # which sub-agent proposed it
    action: str                                # e.g. "publish_content"
    summary: str
    rationale: str
    projected_impact: str
    cost_usd: float = 0.0
    reversibility: Reversibility = Reversibility.reversible
    payload: dict[str, Any] = Field(default_factory=dict)
    # How this action should be measured once it ships (declared by the agent).
    success_metric: str | None = None
    measure_after_days: int = 0
    # Stamped by guardrails:
    blocked: bool = False
    block_reasons: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=_now)


class Decision(str, Enum):
    approve = "approve"
    edit = "edit"
    reject = "reject"


class ApprovalDecision(BaseModel):
    """A human's verdict on a proposed action, fed back into memory."""

    action_id: str
    decision: Decision
    edited_payload: dict[str, Any] | None = None
    note: str | None = None
    decided_by: str | None = None
    decided_at: datetime = Field(default_factory=_now)


class Verdict(str, Enum):
    win = "win"
    loss = "loss"
    neutral = "neutral"


class OutcomeReport(BaseModel):
    """The Analytics agent's measurement of a shipped action vs a baseline."""

    id: str = Field(default_factory=lambda: _id("outcome"))
    tenant_id: str
    brief_id: str
    action_id: str
    role: str                                  # originating agent (e.g. content_seo)
    metric: str
    window_days: int
    baseline: float
    observed: float
    lift_pct: float
    verdict: Verdict
    measured_at: datetime = Field(default_factory=_now)
