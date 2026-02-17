"""News sub-agents — search, RSS parsing, and summarization."""

from __future__ import annotations

from ci_hub.agents.news.sub_agents.news_searcher import NewsSearcherSubAgent
from ci_hub.agents.news.sub_agents.rss_parser import RSSParserSubAgent
from ci_hub.agents.news.sub_agents.summarizer import SummarizerSubAgent

__all__ = ["NewsSearcherSubAgent", "RSSParserSubAgent", "SummarizerSubAgent"]
