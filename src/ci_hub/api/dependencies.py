"""FastAPI dependency injection for shared resources."""

from __future__ import annotations

from functools import lru_cache

from ci_hub.config import Settings, get_settings
from ci_hub.rag.knowledge_base import KnowledgeBase
from ci_hub.utils.llm import LiteLLMWrapper


@lru_cache
def get_cached_settings() -> Settings:
    return get_settings()


def get_llm(settings: Settings | None = None) -> LiteLLMWrapper:
    s = settings or get_cached_settings()
    return LiteLLMWrapper(s.llm)


def get_knowledge_base(settings: Settings | None = None) -> KnowledgeBase:
    s = settings or get_cached_settings()
    return KnowledgeBase(s.qdrant)
