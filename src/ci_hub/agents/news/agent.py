"""NewsAgent — orchestrates parallel search + RSS, dedup, and summarization."""

from __future__ import annotations

import asyncio
from typing import Any

from ci_hub.agents.base import BaseAgent
from ci_hub.agents.news.sub_agents.news_searcher import NewsSearcherSubAgent
from ci_hub.agents.news.sub_agents.rss_parser import RSSParserSubAgent
from ci_hub.agents.news.sub_agents.summarizer import SummarizerSubAgent
from ci_hub.schemas.competitor import Competitor
from ci_hub.schemas.events import NewsItem
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)


class NewsAgent(BaseAgent):
    """Monitor competitor news via search APIs and RSS, then summarize."""

    name: str = "news_agent"

    def _init_sub_agents(self) -> None:
        self.sub_agents["news_searcher"] = NewsSearcherSubAgent(self.settings, self.llm)
        self.sub_agents["rss_parser"] = RSSParserSubAgent(self.settings, self.llm)
        self.sub_agents["summarizer"] = SummarizerSubAgent(self.settings, self.llm)

    async def execute(self, input_data: Any) -> dict[str, Any]:
        """Gather news for a list of Competitors.

        Steps:
            1. Fan out search + RSS per competitor in parallel.
            2. Merge all results and dedup by URL.
            3. Summarize each unique article via LLM.
        """
        competitors: list[Competitor] = input_data
        searcher: NewsSearcherSubAgent = self.sub_agents["news_searcher"]  # type: ignore[assignment]
        rss_parser: RSSParserSubAgent = self.sub_agents["rss_parser"]  # type: ignore[assignment]
        summarizer: SummarizerSubAgent = self.sub_agents["summarizer"]  # type: ignore[assignment]

        # Step 1: parallel search + RSS for every competitor
        search_coros = [searcher.execute(c) for c in competitors]
        rss_coros = [rss_parser.execute(c) for c in competitors]
        all_results = await asyncio.gather(
            *search_coros, *rss_coros, return_exceptions=True,
        )

        raw_items: list[NewsItem] = []
        for result in all_results:
            if isinstance(result, BaseException):
                log.warning("news_agent_sub_error", error=str(result))
                continue
            raw_items.extend(result)

        log.info("news_raw_collected", count=len(raw_items))

        # Step 2: global dedup by URL
        unique_items = self._dedup_by_url(raw_items)
        log.info("news_after_dedup", count=len(unique_items))

        if not unique_items:
            return {"news_items": []}

        # Step 3: summarize via LLM (fan-out with semaphore)
        enriched = await summarizer.execute_batch(unique_items)
        log.info("news_summarized", count=len(enriched))

        return {"news_items": enriched}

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
