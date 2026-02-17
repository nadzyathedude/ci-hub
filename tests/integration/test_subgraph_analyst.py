"""Integration test for analyst subgraph with fact-check retry loop."""

from __future__ import annotations

import pytest

from ci_hub.schemas.analysis import AnalystSubState

pytestmark = pytest.mark.skipif(
    True,  # Set to False when LLM API is available
    reason="Requires LLM API access",
)


class TestAnalystSubgraph:
    async def test_subgraph_compiles(self):
        from ci_hub.agents.analyst.agent import AnalystAgent
        from ci_hub.config import Settings
        from ci_hub.utils.llm import LiteLLMWrapper

        settings = Settings()
        llm = LiteLLMWrapper(settings.llm)
        agent = AnalystAgent(settings, llm)

        subgraph = agent._build_subgraph()
        assert subgraph is not None

    async def test_retry_loop(self):
        """Verify the fact-check retry loop terminates."""
        from ci_hub.agents.analyst.agent import AnalystAgent
        from ci_hub.config import Settings
        from ci_hub.utils.llm import LiteLLMWrapper

        settings = Settings()
        llm = LiteLLMWrapper(settings.llm)
        agent = AnalystAgent(settings, llm)

        result = await agent.execute({
            "competitor_ids": ["acme"],
            "web_changes": [],
            "news_items": [],
            "price_changes": [],
        })
        assert "analysis" in result
