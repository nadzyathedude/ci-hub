"""Tests for Analyst sub-agents."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from ci_hub.agents.analyst.sub_agents.comparator import ComparatorSubAgent
from ci_hub.agents.analyst.sub_agents.fact_checker import FactCheckerSubAgent
from ci_hub.agents.analyst.sub_agents.rag_retriever import RAGRetrieverSubAgent
from ci_hub.agents.analyst.sub_agents.trend_analyzer import TrendAnalyzerSubAgent
from ci_hub.config import Settings
from ci_hub.utils.llm import LiteLLMWrapper


@pytest.fixture
def settings():
    return Settings()


@pytest.fixture
def mock_llm(settings):
    llm = LiteLLMWrapper(settings.llm)
    llm.acomplete = AsyncMock(
        return_value='{"patterns": ["price increase"], "opportunities": [], "threats": [], "confidence": 0.8}'
    )
    return llm


class TestRAGRetrieverSubAgent:
    @pytest.fixture
    def retriever(self, settings, mock_llm):
        return RAGRetrieverSubAgent(settings, mock_llm)

    def test_name(self, retriever):
        assert retriever.name == "rag_retriever"
        assert retriever.parent_agent == "analyst"


class TestTrendAnalyzerSubAgent:
    @pytest.fixture
    def analyzer(self, settings, mock_llm):
        return TrendAnalyzerSubAgent(settings, mock_llm)

    def test_name(self, analyzer):
        assert analyzer.name == "trend_analyzer"


class TestFactCheckerSubAgent:
    @pytest.fixture
    def checker(self, settings, mock_llm):
        return FactCheckerSubAgent(settings, mock_llm)

    def test_name(self, checker):
        assert checker.name == "fact_checker"


class TestComparatorSubAgent:
    @pytest.fixture
    def comparator(self, settings, mock_llm):
        return ComparatorSubAgent(settings, mock_llm)

    def test_name(self, comparator):
        assert comparator.name == "comparator"
