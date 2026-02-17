"""End-to-end integration test — requires all infrastructure running."""

from __future__ import annotations

import pytest

from ci_hub.config import Settings
from ci_hub.orchestrator.state import CIHubState, RunMode

pytestmark = pytest.mark.skipif(
    True,  # Set to False when all infra is running
    reason="Requires Redis, Qdrant, and Temporal containers",
)


class TestFullPipeline:
    async def test_monitor_cycle(self):
        """Run a full monitoring cycle through the orchestrator."""
        settings = Settings()
        from ci_hub.orchestrator.graph import build_graph
        from ci_hub.utils.llm import LiteLLMWrapper

        llm = LiteLLMWrapper(settings.llm)
        graph = build_graph(settings, llm)
        compiled = graph.compile()

        initial_state: CIHubState = {
            "mode": RunMode.MONITOR,
            "competitors": [
                {
                    "id": "acme",
                    "name": "Acme Corp",
                    "domain": "acme.com",
                    "monitoring": {
                        "watch_urls": ["https://acme.com"],
                        "pricing_urls": ["https://acme.com/pricing"],
                        "news_keywords": ["Acme"],
                        "rss_feeds": [],
                        "frequency": "hourly",
                    },
                },
            ],
            "web_changes": [],
            "news_items": [],
            "price_changes": [],
            "alerts": [],
            "errors": [],
        }

        result = await compiled.ainvoke(initial_state)
        assert "web_changes" in result or "errors" in result

    async def test_digest_cycle(self):
        """Run a full digest generation cycle."""
        settings = Settings()
        from ci_hub.orchestrator.graph import build_graph
        from ci_hub.utils.llm import LiteLLMWrapper

        llm = LiteLLMWrapper(settings.llm)
        graph = build_graph(settings, llm)
        compiled = graph.compile()

        initial_state: CIHubState = {
            "mode": RunMode.DIGEST,
            "competitors": [{"id": "acme", "name": "Acme Corp", "domain": "acme.com"}],
            "errors": [],
        }

        result = await compiled.ainvoke(initial_state)
        assert result is not None
