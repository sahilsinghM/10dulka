from __future__ import annotations

from ..models import ProposedAction, Reversibility, Tenant


def apply_guardrails(action: ProposedAction, tenant: Tenant) -> ProposedAction:
    """Stamp an action with block reasons *before* it can be proposed.

    Guardrails are enforced at proposal time, not after the fact — an
    over-budget or off-brand action must never reach the approval inbox as
    something one click away from shipping.
    """
    reasons: list[str] = []

    if tenant.monthly_budget_usd and action.cost_usd > tenant.monthly_budget_usd:
        reasons.append(
            f"cost ${action.cost_usd:.2f} exceeds monthly budget "
            f"${tenant.monthly_budget_usd:.2f}"
        )

    haystack = f"{action.summary}\n{action.payload.get('body', '')}".lower()
    for claim in tenant.banned_claims:
        if claim.lower() in haystack:
            reasons.append(f"contains banned claim: {claim!r}")

    action.blocked = bool(reasons)
    action.block_reasons = reasons
    return action


def requires_human_approval(action: ProposedAction, tenant: Tenant) -> bool:
    """Copilot policy: a human reviews everything unless it is provably safe to
    auto-approve (cheap, reversible, unblocked). Loosening this threshold is the
    path to supervised autonomy.
    """
    if action.blocked:
        return True
    if action.reversibility != Reversibility.reversible:
        return True
    # Auto-approve only when the tenant has opted into a positive threshold and
    # the action is within it. Default (0) => copilot reviews everything.
    if tenant.auto_approve_under_usd <= 0:
        return True
    return action.cost_usd > tenant.auto_approve_under_usd
