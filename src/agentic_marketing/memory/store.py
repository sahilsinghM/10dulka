from __future__ import annotations

from typing import Any


class MemoryStore:
    """Per-tenant long-term + sub-agent memory, wrapping Mem0.

    Phase 0 uses Mem0; the in-house institutional-memory layer (episodic +
    semantic playbooks over a vector store + graph) is the later moat.

    Multi-tenant isolation: every read/write is namespaced by ``tenant_id``
    (optionally also by agent ``role`` for sub-memory). We never query across
    tenants — the scope key is the hard boundary.
    """

    def __init__(self, client: Any | None = None) -> None:
        self._client = client
        # Used when Mem0 isn't installed/configured (offline dev + tests).
        self._fallback: dict[str, list[dict[str, Any]]] = {}

    @classmethod
    def create(cls) -> "MemoryStore":
        client = None
        try:  # Mem0 is optional in Phase 0.
            from mem0 import Memory  # type: ignore

            client = Memory()
        except Exception:
            client = None
        return cls(client=client)

    @property
    def backend(self) -> str:
        return "mem0" if self._client is not None else "in-process"

    @staticmethod
    def _scope(tenant_id: str, role: str | None = None) -> str:
        return f"{tenant_id}:{role}" if role else tenant_id

    def remember(
        self,
        tenant_id: str,
        text: str,
        role: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        scope = self._scope(tenant_id, role)
        if self._client is not None:
            self._client.add(text, user_id=scope, metadata=metadata or {})
            return
        self._fallback.setdefault(scope, []).append({"text": text, "metadata": metadata or {}})

    def recall(
        self,
        tenant_id: str,
        query: str,
        role: str | None = None,
        limit: int = 5,
    ) -> list[Any]:
        scope = self._scope(tenant_id, role)
        if self._client is not None:
            res = self._client.search(query, user_id=scope, limit=limit)
            return res.get("results", res) if isinstance(res, dict) else res
        return self._fallback.get(scope, [])[-limit:]
