"""ClassifierSubAgent -- LLM few-shot severity classification for incoming events."""

from __future__ import annotations

import json
from typing import Any

from ci_hub.agents.base import BaseSubAgent
from ci_hub.config import Settings
from ci_hub.schemas.events import Alert, Severity
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM_PROMPT = """\
You are a severity classifier for a competitive-intelligence monitoring system.
Given an event dict, assign a severity level and produce an alert.

Severity levels (choose exactly one):
- critical: Competitor launched a major product, acquired a company, massive price cut (>30%), or outage.
- high: Significant pricing change (10-30%), new feature announcement, leadership change.
- medium: Minor pricing tweak (<10%), blog post, small feature update, press mention.
- low: Routine content update, minor news, cosmetic website change.
- info: No action needed; purely informational.

Respond with valid JSON only:
{"severity": "<level>", "title": "<short title>", "body": "<1-2 sentence summary>"}
"""

_FEW_SHOT: list[dict[str, str]] = [
    {
        "role": "user",
        "content": json.dumps({
            "type": "price_change",
            "competitor_id": "acme",
            "plan_name": "Enterprise",
            "old_price": 500,
            "new_price": 300,
            "change_pct": -40.0,
        }),
    },
    {
        "role": "assistant",
        "content": json.dumps({
            "severity": "critical",
            "title": "Acme slashed Enterprise plan by 40%",
            "body": "Acme reduced their Enterprise plan from $500 to $300/mo, a 40% cut that could undercut our positioning.",
        }),
    },
    {
        "role": "user",
        "content": json.dumps({
            "type": "news",
            "competitor_id": "globex",
            "title": "Globex CEO steps down",
            "summary": "The CEO of Globex Corporation announced resignation effective next quarter.",
        }),
    },
    {
        "role": "assistant",
        "content": json.dumps({
            "severity": "high",
            "title": "Globex CEO resignation",
            "body": "Globex CEO announced departure next quarter, signalling potential strategic shift.",
        }),
    },
]


class ClassifierSubAgent(BaseSubAgent):
    """Classify a single event dict into a severity-tagged Alert via LLM few-shot."""

    name: str = "classifier"
    parent_agent: str = "alert_agent"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)

    async def execute(self, input_data: Any) -> Alert:
        """Classify *input_data* (an event dict with a ``type`` key) and return an Alert."""
        event: dict[str, Any] = input_data
        event_type = event.get("type", "unknown")
        competitor_id = event.get("competitor_id", "unknown")

        messages: list[dict[str, str]] = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            *_FEW_SHOT,
            {"role": "user", "content": json.dumps(event)},
        ]

        raw = await self.call_llm(messages, temperature=0.0)

        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            log.warning("classifier_json_parse_error", raw=raw[:200])
            parsed = {"severity": "medium", "title": event_type, "body": raw[:300]}

        severity = Severity(parsed.get("severity", "medium"))

        return Alert(
            competitor_id=competitor_id,
            severity=severity,
            title=parsed.get("title", "Untitled alert"),
            body=parsed.get("body", ""),
            source_event_type=event_type,
        )
