"""AnalystAgent -- orchestrates RAG retrieval, trend analysis, fact-checking, and comparison.

Uses a LangGraph subgraph with a retry loop: when fact-checking fails the
graph cycles back to RAG retrieval (up to ``MAX_RETRIES`` times) before
falling through to the comparator node.
"""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, StateGraph

from ci_hub.agents.base import BaseAgent
from ci_hub.config import Settings
from ci_hub.schemas.analysis import AnalystSubState, CompetitorComparison, TrendAnalysis
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

from ci_hub.agents.analyst.sub_agents.comparator import ComparatorSubAgent
from ci_hub.agents.analyst.sub_agents.fact_checker import FactCheckerSubAgent
from ci_hub.agents.analyst.sub_agents.rag_retriever import RAGRetrieverSubAgent
from ci_hub.agents.analyst.sub_agents.trend_analyzer import TrendAnalyzerSubAgent

log = get_logger(__name__)

MAX_RETRIES = 2


def _after_fact_check(state: AnalystSubState) -> str:
    """Conditional edge: decide next step after fact-checking."""
    if state.get("fact_check_passed", False):
        return "compare"
    if state.get("retry_count", 0) < MAX_RETRIES:
        return "rag_retrieve"
    # Exhausted retries -- proceed to comparison with best-effort data.
    return "compare"


class AnalystAgent(BaseAgent):
    """Top-level Analyst agent with a LangGraph subgraph containing a retry loop."""

    name: str = "analyst"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)
        self._graph = self._build_subgraph()

    # ------------------------------------------------------------------
    # BaseAgent interface
    # ------------------------------------------------------------------

    def _init_sub_agents(self) -> None:
        self.sub_agents = {
            "rag_retriever": RAGRetrieverSubAgent(self.settings, self.llm),
            "trend_analyzer": TrendAnalyzerSubAgent(self.settings, self.llm),
            "fact_checker": FactCheckerSubAgent(self.settings, self.llm),
            "comparator": ComparatorSubAgent(self.settings, self.llm),
        }

    def _build_subgraph(self) -> Any:
        """Construct the Analyst LangGraph subgraph.

        Flow::

            rag_retrieve -> analyze_trends -> fact_check
                    ^                              |
                    |--- retry (count < 2) --------+
                                                   |
                    fact_check_passed -----------> compare -> END
                    retries exhausted -----------> compare -> END
        """
        sg = StateGraph(AnalystSubState)

        # Register nodes
        sg.add_node("rag_retrieve", self.sub_agents["rag_retriever"].as_node())
        sg.add_node("analyze_trends", self.sub_agents["trend_analyzer"].as_node())
        sg.add_node("fact_check", self.sub_agents["fact_checker"].as_node())
        sg.add_node("compare", self.sub_agents["comparator"].as_node())

        # Linear edges
        sg.add_edge("rag_retrieve", "analyze_trends")
        sg.add_edge("analyze_trends", "fact_check")

        # Conditional retry edge after fact_check
        sg.add_conditional_edges(
            "fact_check",
            _after_fact_check,
            {
                "compare": "compare",
                "rag_retrieve": "rag_retrieve",
            },
        )

        sg.add_edge("compare", END)

        # Entry point
        sg.set_entry_point("rag_retrieve")

        return sg.compile()

    async def execute(self, input_data: Any) -> dict[str, Any]:
        """Run the analyst subgraph and return structured results.

        Parameters
        ----------
        input_data:
            Dict with at least ``query`` (str) and ``competitor_ids`` (list[str]).

        Returns
        -------
        dict with ``analysis`` containing ``trend_analysis`` and ``comparison``.
        """
        initial_state: AnalystSubState = {
            "query": input_data.get("query", ""),
            "competitor_ids": input_data.get("competitor_ids", []),
            "rag_chunks": [],
            "trend_analysis": None,
            "fact_check_passed": False,
            "retry_count": 0,
            "comparison": None,
            "errors": [],
        }

        final_state = await self._graph.ainvoke(initial_state)

        trend = (
            TrendAnalysis.model_validate(final_state["trend_analysis"])
            if final_state.get("trend_analysis")
            else None
        )
        comparison = (
            CompetitorComparison.model_validate(final_state["comparison"])
            if final_state.get("comparison")
            else None
        )

        log.info(
            "analyst_done",
            fact_check_passed=final_state.get("fact_check_passed"),
            retries=final_state.get("retry_count", 0),
            has_trend=trend is not None,
            has_comparison=comparison is not None,
        )

        return {
            "analysis": {
                "trend_analysis": trend.model_dump(mode="json") if trend else None,
                "comparison": comparison.model_dump(mode="json") if comparison else None,
                "fact_check_passed": final_state.get("fact_check_passed", False),
                "retry_count": final_state.get("retry_count", 0),
                "errors": final_state.get("errors", []),
            }
        }
