from __future__ import annotations

from ..config import get_settings
from ..models import Brief, ProposedAction, Reversibility
from .base import AgentResult, SubAgent

SYSTEM_PROMPT = """You are the Lifecycle / CRM specialist in an agentic marketing org.
Given a brief, draft a single lifecycle email: subject + a short body with one clear CTA.
Stay on brand and concise."""


class LifecycleAgent(SubAgent):
    """Role 6 vertical: proposes lifecycle emails. The action is cheap ($0) and
    reversible, so under a tenant's autonomy threshold it can auto-ship — the
    natural counterpart to the always-reviewed paid campaigns.
    """

    role = "lifecycle"

    def run(self, brief: Brief, brand_voice: str = "") -> AgentResult:
        context = self.memory.recall(brief.tenant_id, brief.goal, role=self.role)
        body = self._draft(brief, context, brand_voice)
        action = ProposedAction(
            tenant_id=brief.tenant_id,
            brief_id=brief.id,
            role=self.role,
            action="send_lifecycle_email",
            summary=f"Send lifecycle email for: {brief.goal}",
            rationale="Nurtures the user toward activation / retention.",
            projected_impact="Improved activation / engagement within the window.",
            cost_usd=0.0,
            reversibility=Reversibility.reversible,
            success_metric="activation_rate",
            measure_after_days=7,
            payload={"body": body},
        )
        return AgentResult(role=self.role, draft=body, proposed_actions=[action])

    def _draft(self, brief: Brief, context: list, brand_voice: str = "") -> str:
        settings = get_settings()
        if not settings.llm_enabled:
            voice = f"_Brand voice:_ {brand_voice}\n\n" if brand_voice else ""
            return (
                f"# Lifecycle email — {brief.goal}\n\n"
                f"{voice}"
                f"Subject: {brief.goal}\n\n- Hook\n- Value\n- CTA\n\n"
                f"_Prior lessons available:_ {len(list(context))}\n"
                "(LLM disabled - set ANTHROPIC_API_KEY for a full draft.)"
            )

        from langchain_anthropic import ChatAnthropic

        llm = ChatAnthropic(model=settings.model, api_key=settings.anthropic_api_key)
        voice = f"\nBrand voice: {brand_voice}" if brand_voice else ""
        msg = llm.invoke(
            [
                ("system", SYSTEM_PROMPT),
                ("human", f"Brief: {brief.goal}{voice}\nDraft one lifecycle email."),
            ]
        )
        return msg.content if isinstance(msg.content, str) else str(msg.content)
