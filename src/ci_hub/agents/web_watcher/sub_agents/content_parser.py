"""ContentParserSubAgent — LLM-classifies diffs into structured WebChange objects."""

from __future__ import annotations

import json
from typing import Any

from ci_hub.agents.base import BaseSubAgent
from ci_hub.agents.web_watcher.sub_agents.diff_detector import DiffResult
from ci_hub.config import Settings
from ci_hub.schemas.events import ChangeType, Severity, WebChange
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_MAX_DIFF_CHARS = 4000

_SYSTEM_PROMPT = """\
You are a competitive-intelligence analyst. Given a unified diff from a competitor's \
website, classify the change and produce a structured JSON object.

Respond with EXACTLY one JSON object (no markdown fencing):
{
  "change_type": "product" | "pricing" | "feature" | "content" | "other",
  "severity": "critical" | "high" | "medium" | "low" | "info",
  "summary": "<concise 1-2 sentence summary of what changed and why it matters>"
}

Guidelines:
- "pricing" = any price, plan tier, or billing change
- "product" = new product, product rename, major launch
- "feature" = new feature, capability addition, deprecation
- "content" = blog post, docs update, marketing copy
- "other" = anything that doesn't fit the above
- Severity should reflect competitive impact: critical > high > medium > low > info
"""


class ContentParserSubAgent(BaseSubAgent):
    """Uses the LLM to classify a diff and emit a ``WebChange`` event."""

    name: str = "content_parser"
    parent_agent: str = "web_watcher"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)

    async def execute(self, input_data: Any) -> WebChange | None:
        """Classify a ``DiffResult`` into a ``WebChange``.

        Returns ``None`` when the LLM response cannot be parsed.
        """
        diff: DiffResult = input_data

        if not diff.has_changes:
            return None

        truncated_diff = diff.diff_text[:_MAX_DIFF_CHARS]

        user_msg = (
            f"Competitor: {diff.competitor_id}\n"
            f"URL: {diff.url}\n"
            f"Lines added: {diff.added_lines} | removed: {diff.removed_lines}\n\n"
            f"--- diff ---\n{truncated_diff}\n--- end diff ---"
        )

        raw = await self.call_llm(
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.1,
            max_tokens=512,
        )

        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            log.warning("llm_json_parse_error", raw=raw[:200], url=diff.url)
            return None

        try:
            change = WebChange(
                competitor_id=diff.competitor_id,
                url=diff.url,  # type: ignore[arg-type]
                change_type=ChangeType(parsed["change_type"]),
                summary=parsed["summary"],
                diff_snippet=truncated_diff[:1000],
                severity=Severity(parsed["severity"]),
            )
        except (KeyError, ValueError) as exc:
            log.warning("web_change_build_error", error=str(exc), url=diff.url)
            return None

        log.info(
            "change_classified",
            url=diff.url,
            change_type=change.change_type,
            severity=change.severity,
        )
        return change
