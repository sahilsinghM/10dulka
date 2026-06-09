from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Reads from environment / .env.

    Everything is optional so the scaffold imports and the smoke tests run
    offline. When a key is absent the relevant component falls back to a local
    stub (LLM drafting, Mem0, checkpointing).
    """

    model_config = SettingsConfigDict(env_file=".env", env_prefix="", extra="ignore")

    # Models (agents use Sonnet for cost; route a larger Opus model to the
    # orchestrator once it does real cross-agent planning).
    anthropic_api_key: str = ""
    model: str = "claude-sonnet-4-6"

    # Memory plane (Mem0). Empty -> in-process fallback store.
    mem0_api_key: str = ""

    # Durable checkpointing. Empty -> in-memory saver (Phase 0). Set a Postgres
    # URL for cross-restart, multi-process resume in production.
    database_url: str = ""

    # GA4 connector: real metrics for the Analytics agent. credentials_path is a
    # Google service-account JSON; property_id is the default GA4 property (a
    # per-tenant property overrides it via tenant config). Empty -> stub metrics.
    ga4_property_id: str = ""
    ga4_credentials_path: str = ""

    # CORS origins for the web console (comma-separated).
    cors_origins: str = "http://localhost:3000"

    @property
    def llm_enabled(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def ga4_enabled(self) -> bool:
        return bool(self.ga4_credentials_path)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
