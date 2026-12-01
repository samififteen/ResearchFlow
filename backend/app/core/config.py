"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ---- Application ----
    app_name: str = "ResearchFlow AI"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    api_prefix: str = "/api"
    backend_origin: str = "http://localhost:8000"
    frontend_origin: str = "http://localhost:3000"

    # ---- Security ----
    secret_key: str = Field(default="dev-insecure-secret-change-in-production-please")
    access_token_expire_minutes: int = 60 * 24 * 7
    password_min_length: int = 8
    rate_limit_per_minute: int = 120
    auth_rate_limit_per_minute: int = 20
    research_rate_limit_per_hour: int = 12

    # ---- CORS ----
    # Comma separated list of allowed origins.
    cors_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:5173,http://127.0.0.1:5173"
    )

    # ---- Database ----
    database_url: str = "sqlite+aiosqlite:///./researchflow.db"
    db_echo: bool = False

    # ---- Redis (optional) ----
    redis_url: str | None = None
    cache_ttl_seconds: int = 900

    # ---- LLM provider ----
    llm_provider: Literal["openai", "mock"] = "openai"
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.25
    llm_max_tokens: int = 2600
    llm_timeout_seconds: float = 90.0
    llm_max_retries: int = 2

    # ---- Search provider ----
    search_provider: Literal["tavily", "mock"] = "tavily"
    tavily_api_key: str | None = None
    tavily_search_url: str = "https://api.tavily.com/search"
    search_results_per_task: int = 5
    search_depth: str = "advanced"
    fetch_page_content: bool = True
    max_fetch_chars: int = 9000
    http_timeout_seconds: float = 15.0

    # ---- Embeddings ----
    embedding_provider: Literal["sentence-transformers", "hashing"] = "hashing"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dimensions: int = 384

    # ---- Research pipeline limits ----
    max_agents: int = 6
    max_iterations: int = 2
    max_report_revisions: int = 1
    max_sources_per_session: int = 40
    max_claims_per_session: int = 60
    session_hard_timeout_seconds: int = 900
    max_parallel_research: int = 2

    # ---- Demo mode ----
    # When enabled (or when provider keys are missing) the pipeline uses clearly
    # labelled sample fixtures instead of live providers.
    force_demo_mode: bool = False

    @field_validator("cors_origins")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        if "*" in origins:
            return ["*"]
        return origins

    @property
    def llm_configured(self) -> bool:
        return self.llm_provider == "openai" and bool(self.openai_api_key)

    @property
    def search_configured(self) -> bool:
        return self.search_provider == "tavily" and bool(self.tavily_api_key)

    @property
    def demo_mode(self) -> bool:
        """Demo mode is active when explicitly forced or live providers are absent."""
        if self.force_demo_mode:
            return True
        return not (self.llm_configured and self.search_configured)

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
