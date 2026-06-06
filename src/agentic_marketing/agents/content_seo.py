from __future__ import annotations

from ..config import get_settings
from ..models import Brief, ProposedAction, Reversibility
from .base import AgentResult, SubAgent

SYSTEM_PROMPT = """You are the Content & SEO specialist in an agentic marketing org.
Given a brief, produce a concise SEO content plan: target query, search intent,
title, H2 outline, and a short intro draft. Stay on-brand and factual."""


class ContentSeoAgent(SubAgent):
    """Phase 0 wedge: drafts SEO content and proposes publishing it.

    Falls back to a deterministic stub when no LLM key is configured, so the
    full propose -> approve -> reflect loop is exercisable offline.
    """

    role = "content_seo"

    def run(self, brief: Brief) -> AgentResult:
        # Scoped retrieval: this agent's sub-memory for the tenant, not the
        # whole org brain.
        context = self.memory.recall(brief.tenant_id, brief.goal, role=self.role)
        draft = self._draft(brief, context)

        action = ProposedAction(
            tenant_id=brief.tenant_id,
            brief_id=brief.id,
            role=self.role,
            action="publish_content",
            summary=f"Publish SEO article for: {brief.goal}",
            rationale="Targets an organic query with clear intent; compounds owned traffic.",
            projected_impact="Incremental non-brand organic sessions over 60-90 days.",
            cost_usd=0.0,
            reversibility=Reversibility.reversible,
            payload={"body": draft},
        )
        return AgentResult(role=self.role, draft=draft, proposed_actions=[action])

    def _draft(self, brief: Brief, context: list) -> str:
        settings = get_settings()
        if not settings.llm_enabled:
            return self._stub_draft(brief, context)

        from langchain_anthropic import ChatAnthropic

        llm = ChatAnthropic(model=settings.model, api_key=settings.anthropic_api_key)
        ctx = "\n".join(str(c) for c in context) or "(no prior memory)"
        msg = llm.invoke(
            [
                ("system", SYSTEM_PROMPT),
                ("human", f"Brief goal: {brief.goal}\nKnown context:\n{ctx}"),
            ]
        )
        return msg.content if isinstance(msg.content, str) else str(msg.content)

    @staticmethod
    def _stub_draft(brief: Brief, context: list) -> str:
        return (
            f"# {brief.goal}\n\n"
            "**Target intent:** informational / commercial\n\n"
            "## Outline\n- What & why\n- How it works\n- Comparison\n- FAQ\n\n"
            f"_Intro draft:_ A practical guide to {brief.goal}. "
            "(LLM disabled - set ANTHROPIC_API_KEY for a full draft.)\n\n"
            f"_Memory context used:_ {len(list(context))} item(s)."
        )
