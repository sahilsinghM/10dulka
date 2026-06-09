from __future__ import annotations

from ..models import Brief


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
