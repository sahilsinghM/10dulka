from __future__ import annotations

from typing import Any, TypedDict


class CampaignState(TypedDict, total=False):
    """Shared state threaded through the orchestration graph (the blackboard).

    Stored as plain JSON-able dicts so LangGraph can checkpoint and resume it
    across processes / restarts.
    """

    tenant_id: str
    brief: dict[str, Any]
    route: str
    draft: str
    proposed_actions: list[dict[str, Any]]
    approval: dict[str, Any]            # ApprovalDecision dict, set on resume
    result: dict[str, Any]
