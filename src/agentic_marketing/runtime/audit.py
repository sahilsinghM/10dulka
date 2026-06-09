from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class AuditEvent:
    tenant_id: str
    brief_id: str
    event: str
    detail: dict[str, Any] = field(default_factory=dict)
    ts: datetime = field(default_factory=_now)

    def to_dict(self) -> dict:
        return {
            "ts": self.ts.isoformat(),
            "tenant_id": self.tenant_id,
            "brief_id": self.brief_id,
            "event": self.event,
            "detail": self.detail,
        }


class AuditLog:
    """Append-only record of governance events (proposed / decision / measured),
    distinguishing system (auto) vs human actors.

    In-process for now; ship to a durable store later. Tenant-scoped on query.
    """

    def __init__(self) -> None:
        self._events: list[AuditEvent] = []

    def record(self, tenant_id: str, brief_id: str, event: str, **detail: Any) -> None:
        self._events.append(AuditEvent(tenant_id, brief_id, event, detail))

    def query(
        self, tenant_id: str | None = None, brief_id: str | None = None, limit: int = 100
    ) -> list[dict]:
        evs = [
            e
            for e in self._events
            if (tenant_id is None or e.tenant_id == tenant_id)
            and (brief_id is None or e.brief_id == brief_id)
        ]
        evs.sort(key=lambda e: e.ts, reverse=True)
        return [e.to_dict() for e in evs[:limit]]
