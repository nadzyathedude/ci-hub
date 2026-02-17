"""RSSParserSubAgent — parses custom RSS feeds configured per competitor."""

from __future__ import annotations

import asyncio
from calendar import timegm
from datetime import datetime, timedelta, timezone
from typing import Any

import aiohttp
import feedparser

from ci_hub.agents.base import BaseSubAgent
from ci_hub.config import Settings
from ci_hub.schemas.competitor import Competitor
from ci_hub.schemas.events import NewsItem, Sentiment
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)


class RSSParserSubAgent(BaseSubAgent):
    """Fetch and parse competitor-specific RSS feeds with date filtering."""

    name: str = "rss_parser"
    parent_agent: str = "news_agent"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)
        self._lookback_days: int = 7

    async def execute(self, input_data: Any) -> list[NewsItem]:
        """Parse all RSS feeds for a single Competitor."""
        competitor: Competitor = input_data
        feeds = competitor.monitoring.rss_feeds
        if not feeds:
            return []

        tasks = [self._fetch_feed(str(url), competitor) for url in feeds]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        items: list[NewsItem] = []
        for result in results:
            if isinstance(result, BaseException):
                log.warning("rss_feed_error", error=str(result))
                continue
            items.extend(result)
        return items

    async def _fetch_feed(self, url: str, competitor: Competitor) -> list[NewsItem]:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                resp.raise_for_status()
                body = await resp.text()

        feed = await asyncio.to_thread(feedparser.parse, body)
        cutoff = datetime.now(timezone.utc) - timedelta(days=self._lookback_days)

        items: list[NewsItem] = []
        for entry in feed.entries:
            published = self._parse_date(entry)
            if published and published < cutoff:
                continue
            items.append(
                NewsItem(
                    competitor_id=competitor.id,
                    title=entry.get("title", ""),
                    url=entry.get("link", ""),
                    source=feed.feed.get("title", url),
                    published_at=published or datetime.now(timezone.utc),
                    summary=self._extract_summary(entry),
                    sentiment=Sentiment.NEUTRAL,
                )
            )
        return items

    @staticmethod
    def _parse_date(entry: Any) -> datetime | None:
        for attr in ("published_parsed", "updated_parsed"):
            parsed = getattr(entry, attr, None)
            if parsed:
                return datetime.fromtimestamp(timegm(parsed), tz=timezone.utc)
        return None

    @staticmethod
    def _extract_summary(entry: Any) -> str:
        summary = entry.get("summary", "")
        if not summary and hasattr(entry, "content"):
            contents = entry.content
            if contents and isinstance(contents, list):
                summary = contents[0].get("value", "")
        # Strip HTML tags naively for a raw text summary
        import re

        return re.sub(r"<[^>]+>", "", summary).strip()[:500]
