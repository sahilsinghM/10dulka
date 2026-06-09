from __future__ import annotations

from ..config import get_settings
from ..models import Brief, ProposedAction, Reversibility
from .base import AgentResult, SubAgent

SYSTEM_PROMPT = """You are the Content & SEO specialist in an agentic marketing org.
Given a brief, produce a concise SEO content plan: target query, search intent,
title, H2 outline, and a short intro draft. Stay on-brand and factual. Apply any
prior lessons you are given."""


def _render_lessons(context: list) -> list[str]:
    """Pull readable text out of recalled memory items (Mem0 dicts or the
    in-process fallback's ``{text, metadata}`` shape)."""
    lines: list[str] = []
    for item in context:
        if isinstance(item, dict):
            text = item.get("text") or item.get("memory") or item.get("content")
        else:
            text = getattr(item, "text", None) or str(item)
        if text:
            lines.append(str(text))
    return lines


class ContentSeoAgent(SubAgent):
    """Phase 0 wedge: drafts SEO content and proposes publishing it.

    Falls back to a deterministic stub when no LLM key is configured, so the
    full propose -> approve -> reflect loop is exercisable offline.
    """

    role = "content_seo"

    def run(self, brief: Brief, brand_voice: str = "") -> AgentResult:
        # Scoped retrieval: this agent's sub-memory for the tenant, not the
        # whole org brain.
        context = self.memory.recall(brief.tenant_id, brief.goal, role=self.role)
        draft = self._draft(brief, context, brand_voice)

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
            success_metric="organic_sessions",
            measure_after_days=90,
            payload={"body": draft},
        )
        return AgentResult(role=self.role, draft=draft, proposed_actions=[action])

    def _draft(self, brief: Brief, context: list, brand_voice: str = "") -> str:
        settings = get_settings()
        if not settings.llm_enabled:
            return self._stub_draft(brief, context, brand_voice)

        from langchain_anthropic import ChatAnthropic

        llm = ChatAnthropic(model=settings.model, api_key=settings.anthropic_api_key)
        ctx = "\n".join(_render_lessons(context)) or "(no prior memory)"
        voice = f"\nBrand voice: {brand_voice}" if brand_voice else ""
        msg = llm.invoke(
            [
                ("system", SYSTEM_PROMPT),
                ("human", f"Brief goal: {brief.goal}{voice}\nKnown context:\n{ctx}"),
            ]
        )
        return msg.content if isinstance(msg.content, str) else str(msg.content)

    @staticmethod
    def _stub_draft(brief: Brief, context: list, brand_voice: str = "") -> str:
        lessons = _render_lessons(context)
        learned = "\n".join(f"- {line}" for line in lessons) if lessons else "(no prior memory)"
        voice = f"_Brand voice:_ {brand_voice}\n\n" if brand_voice else ""
        return (
            f"# {brief.goal}\n\n"
            "**Target intent:** informational / commercial\n\n"
            f"{voice}"
            "## Outline\n- What & why\n- How it works\n- Comparison\n- FAQ\n\n"
            f"_Intro draft:_ A practical guide to {brief.goal}. "
            "(LLM disabled - set ANTHROPIC_API_KEY for a full draft.)\n\n"
            f"## What we've learned\n{learned}"
        )
