"""Sub-agents for the Analyst agent group."""

from __future__ import annotations

from ci_hub.agents.analyst.sub_agents.comparator import ComparatorSubAgent
from ci_hub.agents.analyst.sub_agents.fact_checker import FactCheckerSubAgent
from ci_hub.agents.analyst.sub_agents.rag_retriever import RAGRetrieverSubAgent
from ci_hub.agents.analyst.sub_agents.trend_analyzer import TrendAnalyzerSubAgent

__all__ = [
    "ComparatorSubAgent",
    "FactCheckerSubAgent",
    "RAGRetrieverSubAgent",
    "TrendAnalyzerSubAgent",
]
