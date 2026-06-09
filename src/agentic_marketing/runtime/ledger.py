from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ..models import OutcomeReport, ProposedAction


@dataclass
class LedgerEntry:
    action: ProposedAction
    measure_after: datetime
    report: OutcomeReport | None = None

    @property
    def measured(self) -> bool:
        return self.report is not None


class OutcomeLedger:
    """Per-tenant record of shipped actions awaiting / holding measurement.

    Phase 1 is in-process; back it with Postgres (alongside the LangGraph
    checkpointer) for durability later. Tenant isolation: every query is keyed
    by tenant_id.
    """

    def __init__(self) -> None:
        self._entries: dict[str, LedgerEntry] = {}  # action_id -> entry

    def enqueue(self, action: ProposedAction, measure_after: datetime) -> LedgerEntry:
        entry = LedgerEntry(action=action, measure_after=measure_after)
        self._entries[action.id] = entry
        return entry

    def record(self, report: OutcomeReport) -> None:
        entry = self._entries.get(report.action_id)
        if entry is not None:
            entry.report = report

    def for_brief(self, brief_id: str) -> list[LedgerEntry]:
        return [e for e in self._entries.values() if e.action.brief_id == brief_id]

    def pending(self, tenant_id: str | None = None) -> list[LedgerEntry]:
        return [
            e
            for e in self._entries.values()
            if not e.measured and (tenant_id is None or e.action.tenant_id == tenant_id)
        ]

    def reports(self, tenant_id: str) -> list[OutcomeReport]:
        return [
            e.report
            for e in self._entries.values()
            if e.report is not None and e.action.tenant_id == tenant_id
        ]

    def committed_spend(self, tenant_id: str) -> float:
        """Total cost of shipped actions for a tenant — the basis for shared
        budget arbitration across competing briefs."""
        return sum(
            e.action.cost_usd for e in self._entries.values() if e.action.tenant_id == tenant_id
        )
