"""Node functions wrapping each top-level agent for the orchestrator graph."""

from __future__ import annotations

import asyncio
from typing import Any

from ci_hub.agents.alerts.agent import AlertAgent
from ci_hub.agents.analyst.agent import AnalystAgent
from ci_hub.agents.digest.agent import DigestAgent
from ci_hub.agents.news.agent import NewsAgent
from ci_hub.agents.pricing.agent import PricingAgent
from ci_hub.agents.web_watcher.agent import WebWatcher
from ci_hub.config import Settings
from ci_hub.schemas.competitor import Competitor
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)


def _deserialize_competitors(state: dict) -> list[Competitor]:
    return [Competitor.model_validate(c) for c in state.get("competitors", [])]


def make_web_watcher_node(settings: Settings, llm: LiteLLMWrapper):
    agent = WebWatcher(settings, llm)

    async def web_watcher_node(state: dict) -> dict:
        competitors = _deserialize_competitors(state)
        result = await agent.run(competitors)
        return {"web_changes": result.get("web_changes", [])}

    return web_watcher_node


def make_news_node(settings: Settings, llm: LiteLLMWrapper):
    agent = NewsAgent(settings, llm)

    async def news_node(state: dict) -> dict:
        competitors = _deserialize_competitors(state)
        result = await agent.run(competitors)
        return {"news_items": result.get("news_items", [])}

    return news_node


def make_pricing_node(settings: Settings, llm: LiteLLMWrapper):
    agent = PricingAgent(settings, llm)

    async def pricing_node(state: dict) -> dict:
        competitors = _deserialize_competitors(state)
        result = await agent.run(competitors)
        return {"price_changes": result.get("price_changes", [])}

    return pricing_node


async def fan_out_scrapers_node(state: dict) -> dict:
    """Parallel execution of web_watcher + news + pricing is handled by graph structure."""
    return state


def make_analyst_node(settings: Settings, llm: LiteLLMWrapper):
    agent = AnalystAgent(settings, llm)

    async def analyst_node(state: dict) -> dict:
        result = await agent.run(state)
        return {"analysis": result.get("analysis", {})}

    return analyst_node


def make_alert_node(settings: Settings, llm: LiteLLMWrapper):
    agent = AlertAgent(settings, llm)

    async def alert_node(state: dict) -> dict:
        result = await agent.run(state)
        return {"alerts": result.get("alerts", [])}

    return alert_node


def make_digest_node(settings: Settings, llm: LiteLLMWrapper):
    agent = DigestAgent(settings, llm)

    async def digest_node(state: dict) -> dict:
        result = await agent.run(state)
        return {"digest": result.get("digest", {})}

    return digest_node


async def store_results_node(state: dict) -> dict:
    """Placeholder node for storing results to RAG KB."""
    log.info("store_results", changes=len(state.get("web_changes", [])))
    return {}


async def notify_node(state: dict) -> dict:
    """Placeholder node for sending digest notifications."""
    log.info("notify_digest")
    return {}


async def load_week_data_node(state: dict) -> dict:
    """Placeholder node for loading the past week's data for digest generation."""
    log.info("load_week_data")
    return {}
