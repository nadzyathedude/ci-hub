"""TrendAnalyzerSubAgent -- LLM structured output for pattern detection."""

from __future__ import annotations

import json
from typing import Any

from ci_hub.agents.base import BaseSubAgent
from ci_hub.config import Settings
from ci_hub.schemas.analysis import AnalystSubState, TrendAnalysis
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM_PROMPT = """\
You are a competitive intelligence analyst. Given a set of retrieved evidence \
chunks about competitors, identify patterns, opportunities, and threats.

Return a JSON object with the following schema:
{
  "competitor_id": "<primary competitor being analyzed>",
  "period": "<analysis window, e.g. '7d'>",
  "patterns": ["<pattern 1>", ...],
  "opportunities": ["<opportunity 1>", ...],
  "threats": ["<threat 1>", ...],
  "confidence": <float 0-1>,
  "supporting_evidence": ["<quote or reference>", ...]
}

Be precise. Only include patterns clearly supported by the evidence. \
Set confidence lower when evidence is thin or contradictory."""


class TrendAnalyzerSubAgent(BaseSubAgent):
    """Analyzes RAG chunks to produce structured trend analysis via LLM."""

    name: str = "trend_analyzer"
    parent_agent: str = "analyst"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)

    async def execute(self, input_data: Any) -> dict:
        """Produce a ``TrendAnalysis`` from retrieved RAG chunks.

        *input_data* is an ``AnalystSubState`` dict.
        Returns a partial state update with ``trend_analysis``.
        """
        state: AnalystSubState = input_data
        chunks = state.get("rag_chunks", [])
        query = state.get("query", "")
        competitor_ids = state.get("competitor_ids", [])

        if not chunks:
            log.warning("trend_analyzer_no_chunks")
            empty = TrendAnalysis(
                competitor_id=competitor_ids[0] if competitor_ids else "unknown",
                patterns=[],
                confidence=0.0,
            )
            return {"trend_analysis": empty.model_dump(mode="json")}

        evidence_text = "\n---\n".join(
            f"[{c.get('competitor_id', '?')}] (score={c.get('score', 0):.2f}) {c.get('text', '')}"
            for c in chunks[:15]
        )

        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Query: {query}\n"
                    f"Competitors: {', '.join(competitor_ids)}\n\n"
                    f"Evidence:\n{evidence_text}"
                ),
            },
        ]

        analysis = await self.llm.acomplete_structured(
            messages,
            response_model=TrendAnalysis,
        )

        log.info(
            "trend_analysis_done",
            competitor=analysis.competitor_id,
            confidence=analysis.confidence,
            num_patterns=len(analysis.patterns),
        )
        return {"trend_analysis": analysis.model_dump(mode="json")}
