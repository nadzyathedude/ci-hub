"""SiteCrawlerSubAgent — async HTTP crawler with robots.txt and per-domain semaphore."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
from pydantic import HttpUrl

from ci_hub.agents.base import BaseSubAgent
from ci_hub.config import Settings
from ci_hub.utils.circuit_breaker import DomainCircuitBreaker
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_USER_AGENT = "CI-Hub-Bot/1.0 (+https://ci-hub.dev/bot)"
_DEFAULT_TIMEOUT = 30.0
_PER_DOMAIN_CONCURRENCY = 2


@dataclass
class CrawlRequest:
    """Input for a single page crawl."""

    competitor_id: str
    url: HttpUrl


@dataclass
class CrawlResult:
    """Output of a successful crawl."""

    competitor_id: str
    url: str
    status_code: int
    content: str
    content_type: str = ""
    headers: dict[str, str] = field(default_factory=dict)


class SiteCrawlerSubAgent(BaseSubAgent):
    """Fetches pages via httpx with robots.txt respect and per-domain rate limiting."""

    name: str = "site_crawler"
    parent_agent: str = "web_watcher"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)
        self._domain_semaphores: dict[str, asyncio.Semaphore] = {}
        self._robots_cache: dict[str, RobotFileParser | None] = {}
        self._circuit_breaker = DomainCircuitBreaker(fail_max=3, reset_timeout=120)
        self._concurrency = getattr(settings, "scraper_concurrency", _PER_DOMAIN_CONCURRENCY)

    # ------------------------------------------------------------------
    # Domain helpers
    # ------------------------------------------------------------------

    def _get_domain(self, url: str) -> str:
        return urlparse(url).netloc

    def _get_domain_semaphore(self, url: str) -> asyncio.Semaphore:
        domain = self._get_domain(url)
        if domain not in self._domain_semaphores:
            self._domain_semaphores[domain] = asyncio.Semaphore(_PER_DOMAIN_CONCURRENCY)
        return self._domain_semaphores[domain]

    async def _fetch_robots(self, url: str, client: httpx.AsyncClient) -> RobotFileParser | None:
        """Fetch and cache robots.txt for the given URL's domain."""
        domain = self._get_domain(url)
        if domain in self._robots_cache:
            return self._robots_cache[domain]

        parsed = urlparse(url)
        robots_url = f"{parsed.scheme}://{domain}/robots.txt"
        try:
            resp = await client.get(robots_url, timeout=10.0)
            if resp.status_code == 200:
                rp = RobotFileParser()
                rp.parse(resp.text.splitlines())
                self._robots_cache[domain] = rp
                return rp
        except httpx.HTTPError:
            log.debug("robots_fetch_failed", domain=domain)

        self._robots_cache[domain] = None
        return None

    def _is_allowed(self, rp: RobotFileParser | None, url: str) -> bool:
        if rp is None:
            return True
        return rp.can_fetch(_USER_AGENT, url)

    # ------------------------------------------------------------------
    # Core execute
    # ------------------------------------------------------------------

    async def execute(self, input_data: Any) -> CrawlResult | None:
        """Crawl a single URL.  *input_data* must be a ``CrawlRequest``."""
        req: CrawlRequest = input_data
        url_str = str(req.url)

        if self._circuit_breaker.is_open(url_str):
            log.warning("circuit_open_skip", url=url_str)
            return None

        sem = self._get_domain_semaphore(url_str)

        async with sem:
            async with httpx.AsyncClient(
                headers={"User-Agent": _USER_AGENT},
                follow_redirects=True,
                timeout=_DEFAULT_TIMEOUT,
            ) as client:
                # Respect robots.txt
                rp = await self._fetch_robots(url_str, client)
                if not self._is_allowed(rp, url_str):
                    log.info("robots_disallowed", url=url_str)
                    return None

                breaker = self._circuit_breaker.get_breaker(url_str)
                resp: httpx.Response = await breaker.call_async(
                    client.get, url_str,
                )

                log.info(
                    "crawl_ok",
                    url=url_str,
                    status=resp.status_code,
                    length=len(resp.text),
                )

                return CrawlResult(
                    competitor_id=req.competitor_id,
                    url=url_str,
                    status_code=resp.status_code,
                    content=resp.text,
                    content_type=resp.headers.get("content-type", ""),
                    headers=dict(resp.headers),
                )
