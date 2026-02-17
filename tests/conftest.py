"""Shared test fixtures."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock

import pytest

from ci_hub.config import LLMSettings, Settings
from ci_hub.schemas.competitor import Competitor, MonitoringConfig
from ci_hub.utils.llm import LiteLLMWrapper


@pytest.fixture
def settings() -> Settings:
    return Settings(
        llm=LLMSettings(model="gpt-4o-mini", api_key="test-key"),
    )


@pytest.fixture
def sample_competitor() -> Competitor:
    return Competitor(
        id="acme-corp",
        name="Acme Corporation",
        domain="acme.com",
        description="A leading widget manufacturer",
        monitoring=MonitoringConfig(
            watch_urls=["https://acme.com/products"],
            pricing_urls=["https://acme.com/pricing"],
            news_keywords=["Acme Corporation", "Acme Corp"],
            rss_feeds=[],
        ),
    )


@pytest.fixture
def mock_llm(settings: Settings) -> LiteLLMWrapper:
    llm = LiteLLMWrapper(settings.llm)
    llm.acomplete = AsyncMock(return_value="mocked LLM response")
    llm.acomplete_structured = AsyncMock()
    return llm


@pytest.fixture
def sample_web_changes() -> list[dict[str, Any]]:
    return [
        {
            "competitor_id": "acme-corp",
            "url": "https://acme.com/products",
            "change_type": "product",
            "summary": "Added new enterprise tier",
            "severity": "high",
        },
        {
            "competitor_id": "acme-corp",
            "url": "https://acme.com/pricing",
            "change_type": "pricing",
            "summary": "Price increased by 15%",
            "severity": "critical",
        },
    ]


@pytest.fixture
def sample_period() -> tuple[datetime, datetime]:
    end = datetime.utcnow()
    start = end - timedelta(days=7)
    return start, end
