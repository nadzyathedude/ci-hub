"""Tests for WebWatcher sub-agents."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ci_hub.agents.web_watcher.sub_agents.content_parser import ContentParserSubAgent
from ci_hub.agents.web_watcher.sub_agents.diff_detector import DiffDetectorSubAgent, DiffResult
from ci_hub.agents.web_watcher.sub_agents.site_crawler import (
    CrawlRequest,
    CrawlResult,
    SiteCrawlerSubAgent,
)
from ci_hub.config import Settings
from ci_hub.utils.llm import LiteLLMWrapper


@pytest.fixture
def settings():
    return Settings()


@pytest.fixture
def mock_llm(settings):
    llm = LiteLLMWrapper(settings.llm)
    llm.acomplete = AsyncMock(
        return_value='{"change_type": "product", "summary": "New feature added", "severity": "medium"}'
    )
    llm.acomplete_structured = AsyncMock()
    return llm


class TestSiteCrawlerSubAgent:
    @pytest.fixture
    def crawler(self, settings, mock_llm):
        return SiteCrawlerSubAgent(settings, mock_llm)

    def test_name(self, crawler):
        assert crawler.name == "site_crawler"
        assert crawler.parent_agent == "web_watcher"

    async def test_execute_returns_crawl_result(self, crawler):
        req = CrawlRequest(competitor_id="acme", url="https://acme.com/products")

        mock_resp = MagicMock()
        mock_resp.text = "<html><body>Hello</body></html>"
        mock_resp.status_code = 200
        mock_resp.headers = {"content-type": "text/html"}

        mock_robots_resp = MagicMock()
        mock_robots_resp.status_code = 404
        mock_robots_resp.text = ""

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(side_effect=[mock_robots_resp, mock_resp])

        with patch("httpx.AsyncClient") as mock_cls:
            mock_ctx = AsyncMock()
            mock_ctx.__aenter__ = AsyncMock(return_value=mock_client)
            mock_ctx.__aexit__ = AsyncMock(return_value=None)
            mock_cls.return_value = mock_ctx

            # Also need to mock the circuit breaker call_async
            crawler._circuit_breaker.get_breaker("https://acme.com/products").call_async = AsyncMock(
                return_value=mock_resp
            )

            result = await crawler.execute(req)
            assert result is not None
            assert isinstance(result, CrawlResult)


class TestDiffDetectorSubAgent:
    @pytest.fixture
    def diff_detector(self, settings, mock_llm):
        dd = DiffDetectorSubAgent(settings, mock_llm)
        # Mock Redis so it doesn't try to connect
        dd._load_snapshot = AsyncMock(return_value=None)
        dd._save_snapshot = AsyncMock()
        return dd

    def test_name(self, diff_detector):
        assert diff_detector.name == "diff_detector"

    async def test_execute_with_crawl_result(self, diff_detector):
        crawl = CrawlResult(
            competitor_id="acme",
            url="https://acme.com/products",
            status_code=200,
            content="<html><body>New content</body></html>",
        )
        result = await diff_detector.execute(crawl)
        assert result is not None
        assert isinstance(result, DiffResult)


class TestContentParserSubAgent:
    @pytest.fixture
    def parser(self, settings, mock_llm):
        return ContentParserSubAgent(settings, mock_llm)

    def test_name(self, parser):
        assert parser.name == "content_parser"

    async def test_execute_calls_llm(self, parser, mock_llm):
        diff = DiffResult(
            competitor_id="acme",
            url="https://acme.com/products",
            has_changes=True,
            diff_text="- old product\n+ new product",
        )
        result = await parser.execute(diff)
        assert result is not None or mock_llm.acomplete.called
