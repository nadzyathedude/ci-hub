"""Central orchestrator state definition."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, TypedDict


class RunMode(StrEnum):
    MONITOR = "monitor"
    DIGEST = "digest"


class CIHubState(TypedDict, total=False):
    """Top-level LangGraph state for the CI Hub orchestrator."""

    mode: str
    competitors: list[dict]
    config: dict[str, Any]

    # Scraper results
    web_changes: list[dict]
    news_items: list[dict]
    price_changes: list[dict]

    # Analysis
    analysis: dict[str, Any]

    # Alerts
    alerts: list[dict]

    # Digest
    digest: dict[str, Any]

    # Errors & metrics
    errors: list[str]
    metrics: dict[str, Any]
