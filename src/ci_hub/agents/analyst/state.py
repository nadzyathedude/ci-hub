"""Analyst subgraph state definition."""

from __future__ import annotations

from typing import TypedDict


class AnalystSubState(TypedDict, total=False):
    """Internal state for the Analyst LangGraph subgraph.

    Re-exported from schemas.analysis for convenience; the canonical
    definition lives in ``ci_hub.schemas.analysis``.
    """

    query: str
    competitor_ids: list[str]
    rag_chunks: list[dict]
    trend_analysis: dict | None
    fact_check_passed: bool
    retry_count: int
    comparison: dict | None
    errors: list[str]
