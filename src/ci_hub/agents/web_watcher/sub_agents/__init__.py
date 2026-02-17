"""Sub-agents for the WebWatcher agent group."""

from __future__ import annotations

from ci_hub.agents.web_watcher.sub_agents.content_parser import ContentParserSubAgent
from ci_hub.agents.web_watcher.sub_agents.diff_detector import DiffDetectorSubAgent
from ci_hub.agents.web_watcher.sub_agents.site_crawler import SiteCrawlerSubAgent

__all__ = [
    "ContentParserSubAgent",
    "DiffDetectorSubAgent",
    "SiteCrawlerSubAgent",
]
