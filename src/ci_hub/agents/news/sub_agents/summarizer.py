"""SummarizerSubAgent — LLM-powered summarization with sentiment and relevance tags."""

from __future__ import annotations

import json
from typing import Any

from ci_hub.agents.base import BaseSubAgent
from ci_hub.schemas.events import NewsItem, Sentiment
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM_PROMPT = """\
You are a competitive-intelligence analyst. Given a news article about a company, produce a JSON object with:
- "summary": 1-2 sentence summary of the key facts (string)
- "sentiment": one of "positive", "negative", "neutral" (string)
- "relevance_score": 0.0-1.0 float indicating competitive relevance
Respond ONLY with valid JSON, no extra text."""

_USER_TEMPLATE = """\
Company: {competitor_id}
Title: {title}
Source: {source}
Published: {published_at}
Content: {content}"""


class SummarizerSubAgent(BaseSubAgent):
    """Enrich a NewsItem with an LLM-generated summary, sentiment, and relevance score."""

    name: str = "summarizer"
    parent_agent: str = "news_agent"

    async def execute(self, input_data: Any) -> NewsItem:
        """Summarize and tag a single NewsItem."""
        item: NewsItem = input_data
        content = item.summary or item.title

        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": _USER_TEMPLATE.format(
                    competitor_id=item.competitor_id,
                    title=item.title,
                    source=item.source,
                    published_at=item.published_at.isoformat(),
                    content=content,
                ),
            },
        ]

        try:
            raw = await self.call_llm(messages, temperature=0.1, max_tokens=256)
            parsed = json.loads(raw)
            item = item.model_copy(
                update={
                    "summary": parsed.get("summary", item.summary),
                    "sentiment": Sentiment(parsed.get("sentiment", "neutral")),
                    "relevance_score": float(parsed.get("relevance_score", 0.5)),
                },
            )
        except (json.JSONDecodeError, ValueError, KeyError) as exc:
            log.warning("summarizer_parse_error", error=str(exc), title=item.title)

        return item
