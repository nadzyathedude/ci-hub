"""Stream names and event envelope schema for the event bus."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class StreamName(StrEnum):
    WEB_CHANGES = "ci_hub:stream:web_changes"
    NEWS_ITEMS = "ci_hub:stream:news_items"
    PRICE_CHANGES = "ci_hub:stream:price_changes"
    ALERTS = "ci_hub:stream:alerts"
    AGENT_EVENTS = "ci_hub:stream:agent_events"


class EventEnvelope(BaseModel):
    """Standard wrapper for all events on the bus."""

    event_type: str
    stream: str
    payload: dict
    correlation_id: str = ""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    source_agent: str = ""
