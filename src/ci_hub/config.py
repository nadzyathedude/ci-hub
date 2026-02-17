"""Application settings loaded from environment variables."""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CI_HUB_LLM__")

    model: str = "gpt-4o-mini"
    api_key: str = ""
    temperature: float = 0.2
    max_tokens: int = 4096
    request_timeout: int = 60
    max_retries: int = 3


class QdrantSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CI_HUB_QDRANT__")

    url: str = "http://localhost:6333"
    collection: str = "ci_hub"
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536


class RedisSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CI_HUB_REDIS__")

    url: str = "redis://localhost:6379/0"


class TemporalSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CI_HUB_TEMPORAL__")

    host: str = "localhost:7233"
    namespace: str = "ci-hub"
    task_queue: str = "ci-hub-tasks"


class APISettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CI_HUB_API__")

    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])


class Settings(BaseSettings):
    """Root settings — aggregates all nested configs."""

    model_config = SettingsConfigDict(env_prefix="CI_HUB_")

    llm: LLMSettings = Field(default_factory=LLMSettings)
    qdrant: QdrantSettings = Field(default_factory=QdrantSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    temporal: TemporalSettings = Field(default_factory=TemporalSettings)
    api: APISettings = Field(default_factory=APISettings)

    slack_webhook_url: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    scraper_concurrency: int = 5
    sub_agent_concurrency: int = 10
    max_retries: int = 3


def get_settings() -> Settings:
    return Settings()
