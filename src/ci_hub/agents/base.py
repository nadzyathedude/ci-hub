"""Base classes for the agent / sub-agent hierarchy.

BaseSubAgent — stateless, owns a single capability, runs in fan-out.
BaseAgent    — owns N sub-agents, orchestrates via asyncio.gather or LangGraph subgraph.
"""

from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from typing import Any, Callable

from ci_hub.config import Settings
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger
from ci_hub.utils.metrics import AgentMetrics, SubAgentMetrics

log = get_logger(__name__)


class BaseSubAgent(ABC):
    """Stateless sub-agent that performs a single task."""

    name: str = "base_sub_agent"
    parent_agent: str = "unknown"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        self.settings = settings
        self.llm = llm
        self._semaphore = asyncio.Semaphore(settings.sub_agent_concurrency)
        self._metrics = SubAgentMetrics(self.parent_agent, self.name)

    @abstractmethod
    async def execute(self, input_data: Any) -> Any:
        """Execute the sub-agent on a single input."""

    async def execute_batch(self, items: list[Any]) -> list[Any]:
        """Fan-out execute() over a list of items with concurrency control."""
        results: list[Any] = []
        errors: list[Exception] = []

        async def _run(item: Any) -> Any:
            async with self._semaphore:
                start = time.monotonic()
                try:
                    result = await self.execute(item)
                    self._metrics.record_run("success")
                    return result
                except Exception as exc:
                    self._metrics.record_run("error")
                    errors.append(exc)
                    log.warning(
                        "sub_agent_error",
                        sub_agent=self.name,
                        error=str(exc),
                    )
                    return None
                finally:
                    self._metrics.observe_duration(time.monotonic() - start)

        results = await asyncio.gather(*[_run(item) for item in items])
        return [r for r in results if r is not None]

    async def call_llm(
        self,
        messages: list[dict[str, str]],
        **kwargs: Any,
    ) -> str:
        return await self.llm.acomplete(messages, **kwargs)

    def as_node(self) -> Callable:
        """Return a LangGraph-compatible node function."""

        async def _node(state: dict) -> dict:
            result = await self.execute(state)
            if isinstance(result, dict):
                return result
            return {"result": result}

        _node.__name__ = self.name
        return _node


class BaseAgent(ABC):
    """Top-level agent that owns and orchestrates sub-agents."""

    name: str = "base_agent"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        self.settings = settings
        self.llm = llm
        self.sub_agents: dict[str, BaseSubAgent] = {}
        self._metrics = AgentMetrics(self.name)
        self._init_sub_agents()

    @abstractmethod
    def _init_sub_agents(self) -> None:
        """Initialize all sub-agents owned by this agent."""

    @abstractmethod
    async def execute(self, input_data: Any) -> dict[str, Any]:
        """Run the agent, returning a partial state update."""

    async def run(self, input_data: Any) -> dict[str, Any]:
        """Execute with metrics tracking."""
        start = time.monotonic()
        try:
            result = await self.execute(input_data)
            self._metrics.record_run("success")
            return result
        except Exception:
            self._metrics.record_run("error")
            raise
        finally:
            self._metrics.observe_duration(time.monotonic() - start)

    def _build_subgraph(self) -> Any:
        """Override to build a LangGraph subgraph. Optional."""
        return None
