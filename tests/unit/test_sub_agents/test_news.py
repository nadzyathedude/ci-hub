"""Tests for News sub-agents."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from ci_hub.agents.news.sub_agents.news_searcher import NewsSearcherSubAgent
from ci_hub.agents.news.sub_agents.rss_parser import RSSParserSubAgent
from ci_hub.agents.news.sub_agents.summarizer import SummarizerSubAgent
from ci_hub.config import Settings
from ci_hub.schemas.competitor import Competitor, MonitoringConfig
from ci_hub.schemas.events import NewsItem, Sentiment
from ci_hub.utils.llm import LiteLLMWrapper


@pytest.fixture
def settings():
    return Settings()


@pytest.fixture
def mock_llm(settings):
    llm = LiteLLMWrapper(settings.llm)
    llm.acomplete = AsyncMock(
        return_value='{"summary": "Test summary", "sentiment": "positive", "relevance_score": 0.8}'
    )
    return llm


@pytest.fixture
def competitor():
    return Competitor(
        id="acme",
        name="Acme Corp",
        domain="acme.com",
        monitoring=MonitoringConfig(
            news_keywords=["Acme Corp"],
            rss_feeds=["https://news.acme.com/rss"],
        ),
    )


class TestNewsSearcherSubAgent:
    @pytest.fixture
    def searcher(self, settings, mock_llm):
        return NewsSearcherSubAgent(settings, mock_llm)

    def test_name(self, searcher):
        assert searcher.name == "news_searcher"
        assert searcher.parent_agent == "news_agent"

    async def test_execute_returns_list(self, searcher, competitor):
        result = await searcher.execute(competitor)
        assert isinstance(result, list)


class TestRSSParserSubAgent:
    @pytest.fixture
    def rss_parser(self, settings, mock_llm):
        return RSSParserSubAgent(settings, mock_llm)

    def test_name(self, rss_parser):
        assert rss_parser.name == "rss_parser"


class TestSummarizerSubAgent:
    @pytest.fixture
    def summarizer(self, settings, mock_llm):
        return SummarizerSubAgent(settings, mock_llm)

    def test_name(self, summarizer):
        assert summarizer.name == "summarizer"

    async def test_execute_enriches_item(self, summarizer, mock_llm):
        item = NewsItem(
            competitor_id="acme",
            title="Acme raises $50M",
            url="https://techcrunch.com/acme",
            source="TechCrunch",
            published_at=datetime.utcnow(),
        )
        result = await summarizer.execute(item)
        assert result is not None
