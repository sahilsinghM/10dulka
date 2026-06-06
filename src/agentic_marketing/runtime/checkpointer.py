from __future__ import annotations

from typing import Any

from ..config import get_settings


def make_checkpointer() -> Any:
    """Durable execution backend.

    Phase 0 uses an in-memory saver. Set DATABASE_URL to a Postgres connection
    string for cross-restart, multi-process resume in production (so a brief can
    sit in the approval inbox for days and still resume cleanly).
    """
    settings = get_settings()
    if settings.database_url:
        try:
            from langgraph.checkpoint.postgres import PostgresSaver

            return PostgresSaver.from_conn_string(settings.database_url)
        except Exception:
            pass

    from langgraph.checkpoint.memory import MemorySaver

    return MemorySaver()
