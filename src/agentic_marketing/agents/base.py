from __future__ import annotations

from abc import ABC, abstractmethod

from pydantic import BaseModel, Field

from ..memory.store import MemoryStore
from ..models import Brief, ProposedAction
from ..tools.mcp import ConnectorRegistry


class AgentResult(BaseModel):
    role: str
    draft: str
    proposed_actions: list[ProposedAction] = Field(default_factory=list)


class SubAgent(ABC):
    """Base class for a specialist marketing sub-agent.

    Each concrete agent owns a narrow charter, a scoped slice of memory, and a
    scoped set of MCP connectors — deliberately narrow so it stays cheap, safe,
    and good at one job.
    """

    role: str = "base"

    def __init__(self, memory: MemoryStore, registry: ConnectorRegistry | None = None) -> None:
        self.memory = memory
        self.registry = registry or ConnectorRegistry()

    @abstractmethod
    def run(self, brief: Brief, brand_voice: str = "") -> AgentResult:
        ...
