from __future__ import annotations

from ..models import Brief
from ..runtime.ledger import OutcomeLedger


class Orchestrator:
    """The CMO agent: decompose goals into briefs, route each to its owning
    sub-agent, sequence dependencies, arbitrate shared budget/brand, aggregate,
    and report.

    Phase 0 has a single wedge agent, so planning and routing are trivial. The
    interface is shaped for the cross-agent logic that grows in later phases.
    """

    def plan(self, brief: Brief) -> list[Brief]:
        # Decompose a high-level goal into sub-briefs. Phase 0 = identity.
        return [brief]

    def route(self, brief: Brief) -> str:
        # Map a brief to exactly one owning sub-agent role (MECE).
        return "content_seo"

    def report(self, tenant_id: str, ledger: OutcomeLedger) -> dict:
        """Aggregate measured outcomes into a tenant ROI summary."""
        reports = ledger.reports(tenant_id)
        verdicts = {"win": 0, "loss": 0, "neutral": 0}
        for r in reports:
            verdicts[r.verdict.value] += 1
        avg_lift = round(sum(r.lift_pct for r in reports) / len(reports), 2) if reports else 0.0
        return {
            "tenant_id": tenant_id,
            "measured": len(reports),
            "pending": len(ledger.pending(tenant_id)),
            "verdicts": verdicts,
            "avg_lift_pct": avg_lift,
        }
