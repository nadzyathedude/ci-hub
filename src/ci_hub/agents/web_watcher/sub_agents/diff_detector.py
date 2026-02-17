"""DiffDetectorSubAgent — compares new crawl content against Redis snapshots."""

from __future__ import annotations

import difflib
import hashlib
import re
from dataclasses import dataclass
from typing import Any

import redis.asyncio as aioredis

from ci_hub.agents.base import BaseSubAgent
from ci_hub.agents.web_watcher.sub_agents.site_crawler import CrawlResult
from ci_hub.config import Settings
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_SNAPSHOT_PREFIX = "ci_hub:snapshot:"
_SNAPSHOT_TTL = 60 * 60 * 24 * 30  # 30 days

# Patterns considered noise and excluded from meaningful diffs
_NOISE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"<!--.*?-->", re.DOTALL),          # HTML comments
    re.compile(r"\b\d{10,13}\b"),                   # Unix timestamps
    re.compile(r"csrf[_-]?token[\"']?\s*[:=]\s*[\"'][^\"']+[\"']", re.IGNORECASE),
    re.compile(r"nonce[\"']?\s*[:=]\s*[\"'][^\"']+[\"']", re.IGNORECASE),
    re.compile(r'"buildId"\s*:\s*"[^"]+"'),         # Next.js build IDs
]

_MIN_MEANINGFUL_LINES = 3


@dataclass
class DiffResult:
    """Output of the diff detector for a single page."""

    competitor_id: str
    url: str
    has_changes: bool
    diff_text: str = ""
    added_lines: int = 0
    removed_lines: int = 0


class DiffDetectorSubAgent(BaseSubAgent):
    """Detects meaningful changes by diffing crawl content against stored snapshots."""

    name: str = "diff_detector"
    parent_agent: str = "web_watcher"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)
        self._redis: aioredis.Redis | None = None
        self._redis_url = settings.redis.url

    # ------------------------------------------------------------------
    # Redis helpers
    # ------------------------------------------------------------------

    async def _get_redis(self) -> aioredis.Redis:
        if self._redis is None:
            self._redis = aioredis.from_url(self._redis_url, decode_responses=True)
        return self._redis

    def _snapshot_key(self, url: str) -> str:
        url_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
        return f"{_SNAPSHOT_PREFIX}{url_hash}"

    async def _load_snapshot(self, url: str) -> str | None:
        r = await self._get_redis()
        return await r.get(self._snapshot_key(url))

    async def _save_snapshot(self, url: str, content: str) -> None:
        r = await self._get_redis()
        await r.set(self._snapshot_key(url), content, ex=_SNAPSHOT_TTL)

    # ------------------------------------------------------------------
    # Noise filtering
    # ------------------------------------------------------------------

    @staticmethod
    def _strip_noise(text: str) -> str:
        """Remove known noisy patterns from content before diffing."""
        for pattern in _NOISE_PATTERNS:
            text = pattern.sub("", text)
        # Collapse whitespace to reduce false positives
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @staticmethod
    def _is_meaningful(diff_lines: list[str]) -> bool:
        """Return True if the diff contains enough real content changes."""
        change_lines = [
            ln for ln in diff_lines
            if ln.startswith("+") or ln.startswith("-")
            if not ln.startswith("+++") and not ln.startswith("---")
        ]
        return len(change_lines) >= _MIN_MEANINGFUL_LINES

    # ------------------------------------------------------------------
    # Core execute
    # ------------------------------------------------------------------

    async def execute(self, input_data: Any) -> DiffResult | None:
        """Compare *input_data* (``CrawlResult``) against the stored snapshot."""
        crawl: CrawlResult = input_data

        clean_content = self._strip_noise(crawl.content)
        old_snapshot = await self._load_snapshot(crawl.url)

        # First visit — store snapshot, no diff to report
        if old_snapshot is None:
            await self._save_snapshot(crawl.url, clean_content)
            log.info("first_snapshot_stored", url=crawl.url)
            return DiffResult(
                competitor_id=crawl.competitor_id,
                url=crawl.url,
                has_changes=False,
            )

        old_clean = self._strip_noise(old_snapshot)

        if old_clean == clean_content:
            log.debug("no_change", url=crawl.url)
            return DiffResult(
                competitor_id=crawl.competitor_id,
                url=crawl.url,
                has_changes=False,
            )

        diff_lines = list(
            difflib.unified_diff(
                old_clean.splitlines(keepends=True),
                clean_content.splitlines(keepends=True),
                fromfile="previous",
                tofile="current",
                lineterm="",
                n=3,
            )
        )

        if not self._is_meaningful(diff_lines):
            log.debug("noise_only_change", url=crawl.url)
            return DiffResult(
                competitor_id=crawl.competitor_id,
                url=crawl.url,
                has_changes=False,
            )

        # Persist new snapshot only when a meaningful diff is confirmed
        await self._save_snapshot(crawl.url, clean_content)

        diff_text = "\n".join(diff_lines)
        added = sum(1 for ln in diff_lines if ln.startswith("+") and not ln.startswith("+++"))
        removed = sum(1 for ln in diff_lines if ln.startswith("-") and not ln.startswith("---"))

        log.info(
            "diff_detected",
            url=crawl.url,
            added=added,
            removed=removed,
        )

        return DiffResult(
            competitor_id=crawl.competitor_id,
            url=crawl.url,
            has_changes=True,
            diff_text=diff_text,
            added_lines=added,
            removed_lines=removed,
        )
