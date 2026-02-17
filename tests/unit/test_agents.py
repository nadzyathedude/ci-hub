"""Tests for top-level agents with mocked sub-agents."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from ci_hub.agents.alerts.agent import AlertAgent
from ci_hub.agents.analyst.agent import AnalystAgent
from ci_hub.agents.digest.agent import DigestAgent
from ci_hub.agents.news.agent import NewsAgent
from ci_hub.agents.pricing.agent import PricingAgent
from ci_hub.agents.web_watcher.agent import WebWatcher
from ci_hub.config import Settings
from ci_hub.schemas.competitor import Competitor, MonitoringConfig
from ci_hub.utils.llm import LiteLLMWrapper


@pytest.fixture
def settings():
    return Settings()


@pytest.fixture
def mock_llm(settings):
    llm = LiteLLMWrapper(settings.llm)
    llm.acomplete = AsyncMock(return_value="{}")
    llm.acomplete_structured = AsyncMock()
    return llm


@pytest.fixture
def competitors():
    return [
        Competitor(
            id="acme",
            name="Acme Corp",
            domain="acme.com",
            monitoring=MonitoringConfig(
                watch_urls=["https://acme.com/products"],
                pricing_urls=["https://acme.com/pricing"],
                news_keywords=["Acme Corp"],
            ),
        ),
    ]


class TestWebWatcher:
    def test_init_sub_agents(self, settings, mock_llm):
        agent = WebWatcher(settings, mock_llm)
        assert "site_crawler" in agent.sub_agents
        assert "diff_detector" in agent.sub_agents
        assert "content_parser" in agent.sub_agents

    def test_name(self, settings, mock_llm):
        agent = WebWatcher(settings, mock_llm)
        assert agent.name == "web_watcher"


class TestNewsAgent:
    def test_init_sub_agents(self, settings, mock_llm):
        agent = NewsAgent(settings, mock_llm)
        assert "news_searcher" in agent.sub_agents
        assert "rss_parser" in agent.sub_agents
        assert "summarizer" in agent.sub_agents

    def test_name(self, settings, mock_llm):
        agent = NewsAgent(settings, mock_llm)
        assert agent.name == "news_agent"


class TestPricingAgent:
    def test_init_sub_agents(self, settings, mock_llm):
        agent = PricingAgent(settings, mock_llm)
        assert "extractor" in agent.sub_agents
        assert "normalizer" in agent.sub_agents
        assert "anomaly_detector" in agent.sub_agents

    def test_name(self, settings, mock_llm):
        agent = PricingAgent(settings, mock_llm)
        assert agent.name == "pricing"


class TestAnalystAgent:
    def test_init_sub_agents(self, settings, mock_llm):
        agent = AnalystAgent(settings, mock_llm)
        assert "rag_retriever" in agent.sub_agents
        assert "trend_analyzer" in agent.sub_agents
        assert "fact_checker" in agent.sub_agents
        assert "comparator" in agent.sub_agents

    def test_name(self, settings, mock_llm):
        agent = AnalystAgent(settings, mock_llm)
        assert agent.name == "analyst"


class TestAlertAgent:
    def test_init_sub_agents(self, settings, mock_llm):
        agent = AlertAgent(settings, mock_llm)
        assert "classifier" in agent.sub_agents
        assert "deduplicator" in agent.sub_agents
        assert "notifier" in agent.sub_agents

    def test_name(self, settings, mock_llm):
        agent = AlertAgent(settings, mock_llm)
        assert agent.name == "alert_agent"


class TestDigestAgent:
    def test_init_sub_agents(self, settings, mock_llm):
        agent = DigestAgent(settings, mock_llm)
        assert "section_writer" in agent.sub_agents
        assert "chart_generator" in agent.sub_agents
        assert "formatter" in agent.sub_agents
        assert "pdf_renderer" in agent.sub_agents

    def test_name(self, settings, mock_llm):
        agent = DigestAgent(settings, mock_llm)
        assert agent.name == "digest_agent"
