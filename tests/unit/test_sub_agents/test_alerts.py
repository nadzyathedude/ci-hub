"""Tests for Alert sub-agents."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from ci_hub.agents.alerts.sub_agents.classifier import ClassifierSubAgent
from ci_hub.agents.alerts.sub_agents.deduplicator import DeduplicatorSubAgent
from ci_hub.agents.alerts.sub_agents.notifier import NotifierSubAgent
from ci_hub.config import Settings
from ci_hub.utils.llm import LiteLLMWrapper


@pytest.fixture
def settings():
    return Settings()


@pytest.fixture
def mock_llm(settings):
    llm = LiteLLMWrapper(settings.llm)
    llm.acomplete = AsyncMock(
        return_value='{"severity": "high", "title": "Major price change", "body": "Pro plan +15%"}'
    )
    return llm


class TestClassifierSubAgent:
    @pytest.fixture
    def classifier(self, settings, mock_llm):
        return ClassifierSubAgent(settings, mock_llm)

    def test_name(self, classifier):
        assert classifier.name == "classifier"
        assert classifier.parent_agent == "alert_agent"


class TestDeduplicatorSubAgent:
    @pytest.fixture
    def deduplicator(self, settings, mock_llm):
        return DeduplicatorSubAgent(settings, mock_llm)

    def test_name(self, deduplicator):
        assert deduplicator.name == "deduplicator"


class TestNotifierSubAgent:
    @pytest.fixture
    def notifier(self, settings, mock_llm):
        return NotifierSubAgent(settings, mock_llm)

    def test_name(self, notifier):
        assert notifier.name == "notifier"
