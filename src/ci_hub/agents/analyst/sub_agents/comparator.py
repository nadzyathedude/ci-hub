"""ComparatorSubAgent -- side-by-side competitive matrix + LLM narrative."""

from __future__ import annotations

import json
from typing import Any

from ci_hub.agents.base import BaseSubAgent
from ci_hub.config import Settings
from ci_hub.schemas.analysis import AnalystSubState, CompetitorComparison
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM_PROMPT = """\
You are a competitive intelligence analyst producing a side-by-side comparison.

You will receive trend analysis data and supporting evidence chunks about \
one or more competitors. Produce a structured comparison.

Return a JSON object:
{
  "competitors": ["<id1>", "<id2>", ...],
  "dimensions": ["pricing", "features", "market_position", "momentum"],
  "matrix": {
    "<competitor_id>": {
      "pricing": "<short assessment>",
      "features": "<short assessment>",
      "market_position": "<short assessment>",
      "momentum": "<short assessment>"
    }
  },
  "narrative": "<2-4 paragraph executive summary comparing the competitors>"
}

Be concise in matrix cells (1-2 sentences). The narrative should synthesize \
insights and highlight the most actionable differences."""


class ComparatorSubAgent(BaseSubAgent):
    """Produces a competitive comparison matrix with an LLM-generated narrative."""

    name: str = "comparator"
    parent_agent: str = "analyst"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)

    async def execute(self, input_data: Any) -> dict:
        """Build a ``CompetitorComparison`` from trend analysis and RAG chunks.

        *input_data* is an ``AnalystSubState`` dict.
        Returns a partial state update with ``comparison``.
        """
        state: AnalystSubState = input_data
        trend_analysis = state.get("trend_analysis")
        chunks = state.get("rag_chunks", [])
        competitor_ids = state.get("competitor_ids", [])
        errors = list(state.get("errors", []))

        evidence_text = "\n---\n".join(
            f"[{c.get('competitor_id', '?')}] {c.get('text', '')}"
            for c in chunks[:15]
        )

        trend_json = json.dumps(trend_analysis, indent=2) if trend_analysis else "{}"

        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Competitors to compare: {', '.join(competitor_ids)}\n\n"
                    f"Trend Analysis:\n{trend_json}\n\n"
                    f"Evidence Chunks:\n{evidence_text}"
                ),
            },
        ]

        comparison = await self.llm.acomplete_structured(
            messages,
            response_model=CompetitorComparison,
        )

        log.info(
            "comparison_done",
            num_competitors=len(comparison.competitors),
            narrative_len=len(comparison.narrative),
        )
        return {"comparison": comparison.model_dump(mode="json")}
