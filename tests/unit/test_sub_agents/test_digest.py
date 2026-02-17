"""Tests for Digest sub-agents."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from ci_hub.agents.digest.sub_agents.chart_generator import ChartGeneratorSubAgent
from ci_hub.agents.digest.sub_agents.formatter import FormatterSubAgent
from ci_hub.agents.digest.sub_agents.pdf_renderer import PDFRendererSubAgent
from ci_hub.agents.digest.sub_agents.section_writer import SectionWriterSubAgent
from ci_hub.config import Settings
from ci_hub.utils.llm import LiteLLMWrapper


@pytest.fixture
def settings():
    return Settings()


@pytest.fixture
def mock_llm(settings):
    llm = LiteLLMWrapper(settings.llm)
    llm.acomplete = AsyncMock(return_value="# Executive Summary\n\nAll quiet this week.")
    return llm


class TestSectionWriterSubAgent:
    @pytest.fixture
    def writer(self, settings, mock_llm):
        return SectionWriterSubAgent(settings, mock_llm)

    def test_name(self, writer):
        assert writer.name == "section_writer"
        assert writer.parent_agent == "digest_agent"


class TestChartGeneratorSubAgent:
    @pytest.fixture
    def chart_gen(self, settings, mock_llm):
        return ChartGeneratorSubAgent(settings, mock_llm)

    def test_name(self, chart_gen):
        assert chart_gen.name == "chart_generator"


class TestFormatterSubAgent:
    @pytest.fixture
    def formatter(self, settings, mock_llm):
        return FormatterSubAgent(settings, mock_llm)

    def test_name(self, formatter):
        assert formatter.name == "formatter"


class TestPDFRendererSubAgent:
    @pytest.fixture
    def renderer(self, settings, mock_llm):
        return PDFRendererSubAgent(settings, mock_llm)

    def test_name(self, renderer):
        assert renderer.name == "pdf_renderer"
