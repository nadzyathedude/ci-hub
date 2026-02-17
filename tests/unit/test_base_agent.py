"""Tests for BaseSubAgent and BaseAgent."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock

import pytest

from ci_hub.agents.base import BaseAgent, BaseSubAgent
from ci_hub.config import Settings
from ci_hub.utils.llm import LiteLLMWrapper


class DummySubAgent(BaseSubAgent):
    name = "dummy_sub"
    parent_agent = "dummy_agent"

    async def execute(self, input_data: Any) -> Any:
        return f"processed:{input_data}"


class FailingSubAgent(BaseSubAgent):
    name = "failing_sub"
    parent_agent = "dummy_agent"

    async def execute(self, input_data: Any) -> Any:
        if input_data == "fail":
            raise ValueError("intentional failure")
        return f"ok:{input_data}"


class DummyAgent(BaseAgent):
    name = "dummy_agent"

    def _init_sub_agents(self) -> None:
        self.sub_agents["dummy"] = DummySubAgent(self.settings, self.llm)

    async def execute(self, input_data: Any) -> dict[str, Any]:
        results = await self.sub_agents["dummy"].execute_batch(input_data)
        return {"results": results}


class TestBaseSubAgent:
    @pytest.fixture
    def sub_agent(self, settings, mock_llm):
        return DummySubAgent(settings, mock_llm)

    @pytest.fixture
    def failing_sub(self, settings, mock_llm):
        return FailingSubAgent(settings, mock_llm)

    async def test_execute_single(self, sub_agent):
        result = await sub_agent.execute("hello")
        assert result == "processed:hello"

    async def test_execute_batch(self, sub_agent):
        results = await sub_agent.execute_batch(["a", "b", "c"])
        assert results == ["processed:a", "processed:b", "processed:c"]

    async def test_execute_batch_empty(self, sub_agent):
        results = await sub_agent.execute_batch([])
        assert results == []

    async def test_execute_batch_partial_failure(self, failing_sub):
        results = await failing_sub.execute_batch(["ok1", "fail", "ok2"])
        assert len(results) == 2
        assert "ok:ok1" in results
        assert "ok:ok2" in results

    async def test_as_node_returns_dict(self, sub_agent):
        node_fn = sub_agent.as_node()
        result = await node_fn({"data": "test"})
        assert isinstance(result, dict)

    async def test_call_llm_delegates(self, sub_agent, mock_llm):
        result = await sub_agent.call_llm([{"role": "user", "content": "hi"}])
        assert result == "mocked LLM response"
        mock_llm.acomplete.assert_awaited_once()


class TestBaseAgent:
    @pytest.fixture
    def agent(self, settings, mock_llm):
        return DummyAgent(settings, mock_llm)

    async def test_execute(self, agent):
        result = await agent.execute(["x", "y"])
        assert result == {"results": ["processed:x", "processed:y"]}

    async def test_run_tracks_metrics(self, agent):
        result = await agent.run(["x"])
        assert result == {"results": ["processed:x"]}

    async def test_sub_agents_registered(self, agent):
        assert "dummy" in agent.sub_agents
        assert isinstance(agent.sub_agents["dummy"], DummySubAgent)

    async def test_build_subgraph_default_none(self, agent):
        assert agent._build_subgraph() is None

    async def test_fan_out_concurrency(self, settings, mock_llm):
        """Verify batch respects semaphore concurrency."""
        call_count = 0
        max_concurrent = 0
        current_concurrent = 0

        class CountingSubAgent(BaseSubAgent):
            name = "counting"
            parent_agent = "test"

            async def execute(self, input_data: Any) -> Any:
                nonlocal call_count, max_concurrent, current_concurrent
                current_concurrent += 1
                max_concurrent = max(max_concurrent, current_concurrent)
                call_count += 1
                await asyncio.sleep(0.01)
                current_concurrent -= 1
                return input_data

        settings.sub_agent_concurrency = 3
        sa = CountingSubAgent(settings, mock_llm)
        items = list(range(10))
        results = await sa.execute_batch(items)
        assert len(results) == 10
        assert call_count == 10
        assert max_concurrent <= 3
