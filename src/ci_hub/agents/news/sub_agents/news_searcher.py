"""NewsSearcherSubAgent — fetches articles from NewsAPI and Google News RSS."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote_plus

import aiohttp
import feedparser

from ci_hub.agents.base import BaseSubAgent
from ci_hub.config import Settings
from ci_hub.schemas.competitor import Competitor
from ci_hub.schemas.events import NewsItem, Sentiment
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_GOOGLE_NEWS_RSS = "https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
_NEWSAPI_EVERYTHING = "https://newsapi.org/v2/everything"


class NewsSearcherSubAgent(BaseSubAgent):
    """Search NewsAPI and Google News RSS for competitor mentions, dedup by URL."""

    name: str = "news_searcher"
    parent_agent: str = "news_agent"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)
        self._newsapi_key: str = getattr(settings, "newsapi_key", "")
        self._lookback_days: int = 7

    async def execute(self, input_data: Any) -> list[NewsItem]:
        """Fetch news for a single Competitor."""
        competitor: Competitor = input_data
        keywords = competitor.monitoring.news_keywords or [competitor.name]
        query = " OR ".join(keywords)

        api_task = self._search_newsapi(query, competitor)
        rss_task = self._search_google_rss(query, competitor)
        api_results, rss_results = await asyncio.gather(
            api_task, rss_task, return_exceptions=True,
        )

        items: list[NewsItem] = []
        for batch in (api_results, rss_results):
            if isinstance(batch, BaseException):
                log.warning("news_search_partial_failure", error=str(batch))
                continue
            items.extend(batch)

        return self._dedup_by_url(items)

    # ------------------------------------------------------------------
    # NewsAPI
    # ------------------------------------------------------------------

    async def _search_newsapi(
        self, query: str, competitor: Competitor,
    ) -> list[NewsItem]:
        if not self._newsapi_key:
            return []

        from_date = (datetime.now(timezone.utc) - timedelta(days=self._lookback_days)).strftime(
            "%Y-%m-%d"
        )
        params = {
            "q": query,
            "from": from_date,
            "sortBy": "publishedAt",
            "pageSize": 20,
            "apiKey": self._newsapi_key,
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(_NEWSAPI_EVERYTHING, params=params, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                resp.raise_for_status()
                data = await resp.json()

        articles: list[dict[str, Any]] = data.get("articles", [])
        return [
            NewsItem(
                competitor_id=competitor.id,
                title=a.get("title", ""),
                url=a["url"],
                source=a.get("source", {}).get("name", "newsapi"),
                published_at=datetime.fromisoformat(
                    a["publishedAt"].replace("Z", "+00:00")
                ),
                summary=a.get("description") or "",
                sentiment=Sentiment.NEUTRAL,
            )
            for a in articles
            if a.get("url")
        ]

    # ------------------------------------------------------------------
    # Google News RSS
    # ------------------------------------------------------------------

    async def _search_google_rss(
        self, query: str, competitor: Competitor,
    ) -> list[NewsItem]:
        url = _GOOGLE_NEWS_RSS.format(query=quote_plus(query))

        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                resp.raise_for_status()
                body = await resp.text()

        feed = await asyncio.to_thread(feedparser.parse, body)
        cutoff = datetime.now(timezone.utc) - timedelta(days=self._lookback_days)

        items: list[NewsItem] = []
        for entry in feed.entries[:20]:
            published = self._parse_rss_date(entry)
            if published and published < cutoff:
                continue
            items.append(
                NewsItem(
                    competitor_id=competitor.id,
                    title=entry.get("title", ""),
                    url=entry.get("link", ""),
                    source="google_news",
                    published_at=published or datetime.now(timezone.utc),
                    sentiment=Sentiment.NEUTRAL,
                )
            )
        return items

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_rss_date(entry: Any) -> datetime | None:
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            from calendar import timegm

            return datetime.fromtimestamp(timegm(entry.published_parsed), tz=timezone.utc)
        return None

    @staticmethod
    def _dedup_by_url(items: list[NewsItem]) -> list[NewsItem]:
        seen: set[str] = set()
        unique: list[NewsItem] = []
        for item in items:
            normalized = str(item.url).rstrip("/")
            if normalized not in seen:
                seen.add(normalized)
                unique.append(item)
        return unique
