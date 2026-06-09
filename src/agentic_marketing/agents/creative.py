from __future__ import annotations

from ..config import get_settings
from ..memory.store import MemoryStore
from ..models import Brief

SYSTEM_PROMPT = """You are the Creative Studio in an agentic marketing org. Produce short,
on-brand ad copy variants — one line each, no preamble."""


class CreativeStudio:
    """Role 10 (horizontal): produces on-brand creative variants that other agents
    request. A service, not a propose-style agent — keeps roles MECE. Stub +
    optional LLM, mirroring the rest of the system's offline fallbacks.
    """

    role = "creative"

    def __init__(self, memory: MemoryStore | None = None) -> None:
        self.memory = memory

    def produce(self, brief: Brief, brand_voice: str = "", n: int = 3) -> list[str]:
        settings = get_settings()
        if not settings.llm_enabled:
            tone = f" ({brand_voice})" if brand_voice else ""
            return [
                f"{brief.goal}: get started today{tone}",
                f"Why teams choose {brief.goal}{tone}",
                f"{brief.goal} — see the difference{tone}",
            ][:n]

        from langchain_anthropic import ChatAnthropic

        llm = ChatAnthropic(model=settings.model, api_key=settings.anthropic_api_key)
        voice = f"\nBrand voice: {brand_voice}" if brand_voice else ""
        msg = llm.invoke(
            [
                ("system", SYSTEM_PROMPT),
                ("human", f"Product/goal: {brief.goal}{voice}\nGive {n} ad copy variants."),
            ]
        )
        text = msg.content if isinstance(msg.content, str) else str(msg.content)
        variants = [ln.strip("-•* ").strip() for ln in text.splitlines() if ln.strip()]
        return variants[:n] or [text]
