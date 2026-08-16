"""Application configuration, loaded from environment / .env. Nothing is hardcoded."""
from __future__ import annotations
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- App ---
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # --- Database (existing placement_agent is the single source of truth) ---
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/placement_agent"
    database_schema: str = "public"

    # --- LLM provider (abstracted; grok default, swappable) ---
    llm_provider: str = "auto"          # auto | grok | mock
    xai_api_key: str = ""
    llm_model: str = "grok-4.3"
    llm_base_url: str = "https://api.x.ai/v1"
    llm_timeout_s: float = 30.0

    # --- Embeddings ---
    embedding_provider: str = "auto"    # auto | sentence_transformer | hash
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384

    # --- Cache ---
    cache_provider: str = "auto"        # auto | redis | memory
    redis_url: str = "redis://localhost:6379/0"
    cache_ttl_s: int = 900

    def async_database_url(self) -> str:
        """Ensure the async driver is used."""
        url = self.database_url
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
