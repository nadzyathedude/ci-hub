"""WebWatcher agent — fan-out crawl, diff, and parse competitor websites."""

from __future__ import annotations

from typing import Any

from ci_hub.agents.base import BaseAgent
from ci_hub.agents.web_watcher.sub_agents.content_parser import ContentParserSubAgent
from ci_hub.agents.web_watcher.sub_agents.diff_detector import DiffDetectorSubAgent, DiffResult
from ci_hub.agents.web_watcher.sub_agents.site_crawler import (
    CrawlRequest,
    CrawlResult,
    SiteCrawlerSubAgent,
)
from ci_hub.config import Settings
from ci_hub.schemas.competitor import Competitor
from ci_hub.schemas.events import WebChange
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)


class WebWatcher(BaseAgent):
    """Monitors competitor websites: crawl -> diff -> classify.

    ``execute()`` accepts a list of :class:`Competitor` objects, crawls all
    ``watch_urls``, diffs the pages against stored snapshots in Redis, and
    uses the LLM to classify every meaningful change into a
    :class:`WebChange` event.

    Returns ``{"web_changes": list[WebChange]}``.
    """

    name: str = "web_watcher"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)

    # ------------------------------------------------------------------
    # Sub-agent setup
    # ------------------------------------------------------------------

    def _init_sub_agents(self) -> None:
        crawler = SiteCrawlerSubAgent(self.settings, self.llm)
        diff = DiffDetectorSubAgent(self.settings, self.llm)
        parser = ContentParserSubAgent(self.settings, self.llm)

        self.sub_agents = {
            crawler.name: crawler,
            diff.name: diff,
            parser.name: parser,
        }

    @property
    def _crawler(self) -> SiteCrawlerSubAgent:
        return self.sub_agents["site_crawler"]  # type: ignore[return-value]

    @property
    def _diff(self) -> DiffDetectorSubAgent:
        return self.sub_agents["diff_detector"]  # type: ignore[return-value]

    @property
    def _parser(self) -> ContentParserSubAgent:
        return self.sub_agents["content_parser"]  # type: ignore[return-value]

    # ------------------------------------------------------------------
    # Pipeline
    # ------------------------------------------------------------------

    @staticmethod
    def _build_crawl_requests(competitors: list[Competitor]) -> list[CrawlRequest]:
        """Expand competitors into a flat list of crawl requests."""
        requests: list[CrawlRequest] = []
        for comp in competitors:
            for url in comp.monitoring.watch_urls:
                requests.append(CrawlRequest(competitor_id=comp.id, url=url))
        return requests

    async def execute(self, input_data: Any) -> dict[str, Any]:
        """Run the full crawl -> diff -> parse pipeline.

        Parameters
        ----------
        input_data:
            A ``list[Competitor]`` to monitor.

        Returns
        -------
        dict with key ``"web_changes"`` containing a ``list[WebChange]``.
        """
        competitors: list[Competitor] = input_data
        crawl_requests = self._build_crawl_requests(competitors)

        if not crawl_requests:
            log.info("no_urls_to_watch", competitor_count=len(competitors))
            return {"web_changes": []}

        log.info(
            "pipeline_start",
            competitor_count=len(competitors),
            url_count=len(crawl_requests),
        )

        # 1. Fan-out crawl
        crawl_results: list[CrawlResult] = await self._crawler.execute_batch(crawl_requests)
        log.info("crawl_phase_done", fetched=len(crawl_results))

        if not crawl_results:
            return {"web_changes": []}

        # 2. Fan-out diff against stored snapshots
        diff_results: list[DiffResult] = await self._diff.execute_batch(crawl_results)
        changed_diffs = [d for d in diff_results if d.has_changes]
        log.info(
            "diff_phase_done",
            total=len(diff_results),
            changed=len(changed_diffs),
        )

        if not changed_diffs:
            return {"web_changes": []}

        # 3. Fan-out LLM classification
        web_changes: list[WebChange] = await self._parser.execute_batch(changed_diffs)
        log.info("parse_phase_done", changes=len(web_changes))

        return {"web_changes": web_changes}
