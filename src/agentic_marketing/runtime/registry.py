from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class BriefRecord:
    brief_id: str
    tenant_id: str
    goal: str
    status: str  # awaiting_approval | shipped | rejected | measured
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)
    draft: str | None = None
    proposed_actions: list[dict[str, Any]] = field(default_factory=list)
    outcomes: list[dict[str, Any]] = field(default_factory=list)

    def summary(self) -> dict:
        return {
            "brief_id": self.brief_id,
            "tenant_id": self.tenant_id,
            "goal": self.goal,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "action_count": len(self.proposed_actions),
            "outcome_count": len(self.outcomes),
        }

    def detail(self) -> dict:
        d = self.summary()
        d.update(
            {
                "draft": self.draft,
                "proposed_actions": self.proposed_actions,
                "outcomes": self.outcomes,
            }
        )
        return d


class BriefRegistry:
    """In-process index of briefs so the UI can list state and pending approvals
    (the LangGraph checkpointer holds per-thread state but no brief index).

    Postgres-backed later. Tenant isolation: queries filter by tenant_id.
    """

    def __init__(self) -> None:
        self._records: dict[str, BriefRecord] = {}

    def upsert(
        self,
        brief_id: str,
        tenant_id: str,
        goal: str,
        status: str,
        draft: str | None = None,
        proposed_actions: list[dict[str, Any]] | None = None,
    ) -> BriefRecord:
        rec = self._records.get(brief_id)
        if rec is None:
            rec = BriefRecord(brief_id=brief_id, tenant_id=tenant_id, goal=goal, status=status)
            self._records[brief_id] = rec
        rec.status = status
        if draft is not None:
            rec.draft = draft
        if proposed_actions is not None:
            rec.proposed_actions = proposed_actions
        rec.updated_at = _now()
        return rec

    def set_status(
        self, brief_id: str, status: str, outcomes: list[dict[str, Any]] | None = None
    ) -> BriefRecord | None:
        rec = self._records.get(brief_id)
        if rec is None:
            return None
        rec.status = status
        if outcomes is not None:
            rec.outcomes = outcomes
        rec.updated_at = _now()
        return rec

    def get(self, brief_id: str) -> BriefRecord | None:
        return self._records.get(brief_id)

    def list(self, tenant_id: str | None = None, status: str | None = None) -> list[BriefRecord]:
        out = [
            r
            for r in self._records.values()
            if (tenant_id is None or r.tenant_id == tenant_id)
            and (status is None or r.status == status)
        ]
        return sorted(out, key=lambda r: r.created_at, reverse=True)

    def tenants(self) -> list[str]:
        return sorted({r.tenant_id for r in self._records.values()})
