from __future__ import annotations

from ..config import get_settings
from ..memory.store import MemoryStore
from ..models import Brief, ProposedAction, Reversibility
from ..tools.mcp import ConnectorRegistry
from .base import AgentResult, SubAgent
from .creative import CreativeStudio

SYSTEM_PROMPT = """You are the Demand Gen / Performance specialist in an agentic marketing org.
Given a brief, propose a paid campaign: channel, audience, budget, and the ad angle. Be specific
and ROI-minded; stay on brand."""

DEFAULT_BUDGET_USD = 1000.0


class PerformanceAgent(SubAgent):
    """Role 5 vertical: proposes paid campaigns. Because the action carries a real
    cost it always needs approval and is subject to shared-budget arbitration.
    Uses the Creative Studio for ad copy.
    """

    role = "performance"

    def __init__(
        self,
        memory: MemoryStore,
        creative: CreativeStudio | None = None,
        registry: ConnectorRegistry | None = None,
    ) -> None:
        super().__init__(memory, registry)
        self.creative = creative or CreativeStudio(memory)

    def run(self, brief: Brief, brand_voice: str = "") -> AgentResult:
        self.memory.recall(brief.tenant_id, brief.goal, role=self.role)
        channel = brief.channel or "google_ads"
        variants = self.creative.produce(brief, brand_voice=brand_voice, n=3)
        plan = self._plan(brief, channel, variants, brand_voice)
        action = ProposedAction(
            tenant_id=brief.tenant_id,
            brief_id=brief.id,
            role=self.role,
            action="launch_campaign",
            summary=f"Launch {channel} campaign for: {brief.goal}",
            rationale="Captures in-market demand at target efficiency.",
            projected_impact="Incremental pipeline within the measurement window.",
            cost_usd=DEFAULT_BUDGET_USD,
            reversibility=Reversibility.partially_reversible,
            success_metric="pipeline",
            measure_after_days=14,
            payload={"channel": channel, "plan": plan, "creative_variants": variants},
        )
        return AgentResult(role=self.role, draft=plan, proposed_actions=[action])

    def _plan(self, brief: Brief, channel: str, variants: list[str], brand_voice: str) -> str:
        settings = get_settings()
        if not settings.llm_enabled:
            voice = f"Brand voice: {brand_voice}\n" if brand_voice else ""
            lines = "\n".join(f"  - {v}" for v in variants)
            return (
                f"# Paid campaign — {brief.goal}\n"
                f"Channel: {channel}\nBudget: ${DEFAULT_BUDGET_USD:.0f}\n{voice}"
                f"Ad copy variants:\n{lines}\n"
                "(LLM disabled - set ANTHROPIC_API_KEY for a full plan.)"
            )

        from langchain_anthropic import ChatAnthropic

        llm = ChatAnthropic(model=settings.model, api_key=settings.anthropic_api_key)
        voice = f"\nBrand voice: {brand_voice}" if brand_voice else ""
        msg = llm.invoke(
            [
                ("system", SYSTEM_PROMPT),
                ("human", f"Brief: {brief.goal}\nChannel: {channel}{voice}\nDraft a concise plan."),
            ]
        )
        return msg.content if isinstance(msg.content, str) else str(msg.content)
