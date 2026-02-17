"""FactCheckerSubAgent -- cross-references claims against RAG KB, flags hallucinations."""

from __future__ import annotations

import json
from typing import Any

from ci_hub.agents.base import BaseSubAgent
from ci_hub.config import Settings
from ci_hub.schemas.analysis import AnalystSubState
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM_PROMPT = """\
You are a rigorous fact-checker for competitive intelligence reports.

You will receive:
1. A trend analysis (JSON) containing claims about competitors.
2. The original evidence chunks that the analysis was based on.

Your job:
- Verify every claim in the analysis against the evidence.
- Flag any claim that is NOT directly supported by the evidence as a hallucination.
- Return a JSON object:
{
  "passed": true/false,
  "verified_claims": ["<claim that is supported>", ...],
  "hallucinations": ["<claim not supported by evidence>", ...],
  "notes": "<brief explanation>"
}

Set "passed" to true ONLY if there are zero hallucinations. \
Be strict: if a claim extrapolates beyond what the evidence states, flag it."""


class FactCheckerSubAgent(BaseSubAgent):
    """Cross-references trend analysis claims against RAG knowledge base."""

    name: str = "fact_checker"
    parent_agent: str = "analyst"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)

    async def execute(self, input_data: Any) -> dict:
        """Fact-check the trend analysis against the RAG chunks.

        *input_data* is an ``AnalystSubState`` dict.
        Returns a partial state update with ``fact_check_passed`` and
        incremented ``retry_count`` when the check fails.
        """
        state: AnalystSubState = input_data
        trend_analysis = state.get("trend_analysis")
        chunks = state.get("rag_chunks", [])
        retry_count = state.get("retry_count", 0)
        errors = list(state.get("errors", []))

        if trend_analysis is None:
            return {
                "fact_check_passed": False,
                "retry_count": retry_count + 1,
                "errors": errors + ["no trend_analysis to fact-check"],
            }

        evidence_text = "\n---\n".join(
            f"[{c.get('competitor_id', '?')}] {c.get('text', '')}"
            for c in chunks[:15]
        )

        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Trend Analysis:\n{json.dumps(trend_analysis, indent=2)}\n\n"
                    f"Evidence Chunks:\n{evidence_text}"
                ),
            },
        ]

        raw = await self.call_llm(
            messages,
            response_format={"type": "json_object"},
        )

        try:
            result = json.loads(raw)
        except json.JSONDecodeError:
            log.error("fact_check_json_parse_error", raw=raw[:200])
            return {
                "fact_check_passed": False,
                "retry_count": retry_count + 1,
                "errors": errors + ["fact-checker returned invalid JSON"],
            }

        passed = bool(result.get("passed", False))
        hallucinations = result.get("hallucinations", [])

        if not passed:
            log.warning(
                "fact_check_failed",
                hallucinations=hallucinations,
                retry_count=retry_count,
            )
            return {
                "fact_check_passed": False,
                "retry_count": retry_count + 1,
                "errors": errors + [f"hallucinations: {hallucinations}"],
            }

        log.info("fact_check_passed", verified=len(result.get("verified_claims", [])))
        return {"fact_check_passed": True}
