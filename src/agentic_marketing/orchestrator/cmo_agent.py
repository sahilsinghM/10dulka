from __future__ import annotations

from ..models import Brief, ProposedAction, Tenant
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

    # Keywords routing a brief to a vertical (checked in priority order).
    _LIFECYCLE_HINTS = (
        "email", "nurture", "lifecycle", "onboarding", "retention", "churn", "win-back", "drip",
        "newsletter",
    )
    _PAID_HINTS = ("paid", "ads", "ad ", "ppc", "campaign", "performance", "google ads", "meta")

    def route(self, brief: Brief) -> str:
        # Map a brief to exactly one owning sub-agent role (MECE). The orchestrator
        # classifies intent across the verticals.
        text = f"{brief.goal} {brief.channel or ''}".lower()
        if any(h in text for h in self._LIFECYCLE_HINTS):
            return "lifecycle"
        if any(h in text for h in self._PAID_HINTS):
            return "performance"
        return "content_seo"

    def arbitrate_budget(
        self, actions: list[ProposedAction], tenant: Tenant, committed_spend: float
    ) -> list[ProposedAction]:
        """Shared-budget arbitration across competing briefs: block any action
        whose cost would push the tenant past its monthly budget. No cap (0) =
        no arbitration."""
        if tenant.monthly_budget_usd <= 0:
            return actions
        remaining = tenant.monthly_budget_usd - committed_spend
        for a in actions:
            if a.cost_usd > remaining:
                a.blocked = True
                a.block_reasons.append(
                    f"exceeds remaining budget ${remaining:.2f} "
                    f"(committed ${committed_spend:.2f} of ${tenant.monthly_budget_usd:.2f})"
                )
        return actions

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
