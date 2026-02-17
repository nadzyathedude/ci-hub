"""Analysis and RAG schemas used by the Analyst agent."""

from __future__ import annotations

from datetime import datetime
from typing import TypedDict

from pydantic import BaseModel, Field


class RAGChunk(BaseModel):
    """A chunk stored/retrieved from the vector knowledge base."""

    id: str
    text: str
    competitor_id: str
    agent: str = Field(..., description="Agent that produced this chunk")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict = Field(default_factory=dict)
    score: float = 0.0


class TrendAnalysis(BaseModel):
    """Structured trend analysis output from the Analyst."""

    competitor_id: str
    period: str = Field(default="7d", description="Analysis window, e.g. '7d', '30d'")
    patterns: list[str] = Field(default_factory=list)
    opportunities: list[str] = Field(default_factory=list)
    threats: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    supporting_evidence: list[str] = Field(default_factory=list)


class CompetitorComparison(BaseModel):
    """Side-by-side competitive comparison matrix."""

    competitors: list[str]
    dimensions: list[str] = Field(
        default_factory=lambda: ["pricing", "features", "market_position", "momentum"]
    )
    matrix: dict[str, dict[str, str]] = Field(
        default_factory=dict,
        description="competitor_id → dimension → assessment",
    )
    narrative: str = ""
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class AnalystSubState(TypedDict, total=False):
    """Internal state for the Analyst LangGraph subgraph."""

    query: str
    competitor_ids: list[str]
    rag_chunks: list[dict]
    trend_analysis: dict | None
    fact_check_passed: bool
    retry_count: int
    comparison: dict | None
    errors: list[str]
