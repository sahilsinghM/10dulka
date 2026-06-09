from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class MCPConnector:
    """A registered MCP server an agent may use.

    Real wiring uses an MCP client (e.g. langchain-mcp-adapters'
    MultiServerMCPClient) with per-tenant OAuth tokens fetched from the
    credential vault at call time — secrets are never stored here.
    """

    name: str
    transport: str                      # "stdio" | "http"
    command_or_url: str
    scopes: list[str] = field(default_factory=list)


# Default connector catalog across the Content/SEO + Performance verticals.
DEFAULT_CONNECTORS: list[MCPConnector] = [
    MCPConnector("google_search_console", "http", "https://mcp.example/gsc", ["read"]),
    MCPConnector("ga4", "http", "https://mcp.example/ga4", ["read"]),
    MCPConnector("cms", "http", "https://mcp.example/cms", ["read", "draft"]),
    MCPConnector("google_ads", "http", "https://mcp.example/google-ads", ["read", "spend"]),
    MCPConnector("meta_ads", "http", "https://mcp.example/meta-ads", ["read", "spend"]),
    MCPConnector("slack", "http", "https://mcp.example/slack", ["notify"]),
]


class ConnectorRegistry:
    """Lookup for the MCP connectors a tenant/agent is allowed to use."""

    def __init__(self, connectors: list[MCPConnector] | None = None) -> None:
        self._by_name = {c.name: c for c in (connectors or DEFAULT_CONNECTORS)}

    def get(self, name: str) -> MCPConnector | None:
        return self._by_name.get(name)

    def list(self) -> list[MCPConnector]:
        return list(self._by_name.values())
