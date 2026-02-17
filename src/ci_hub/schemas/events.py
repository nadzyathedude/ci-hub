"""Event schemas produced by scraper and news agents."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, HttpUrl


class ChangeType(StrEnum):
    PRODUCT = "product"
    PRICING = "pricing"
    FEATURE = "feature"
    CONTENT = "content"
    OTHER = "other"


class Severity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class Sentiment(StrEnum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


class WebChange(BaseModel):
    """A detected change on a competitor website."""

    competitor_id: str
    url: HttpUrl
    change_type: ChangeType
    summary: str
    diff_snippet: str = ""
    severity: Severity = Severity.MEDIUM
    detected_at: datetime = Field(default_factory=datetime.utcnow)


class PriceChange(BaseModel):
    """A detected price change."""

    competitor_id: str
    plan_name: str
    old_price: float | None = None
    new_price: float
    currency: str = "USD"
    billing_period: str = "monthly"
    change_pct: float | None = None
    detected_at: datetime = Field(default_factory=datetime.utcnow)


class NewsItem(BaseModel):
    """A news article about a competitor."""

    competitor_id: str
    title: str
    url: HttpUrl
    source: str
    published_at: datetime
    summary: str = ""
    sentiment: Sentiment = Sentiment.NEUTRAL
    relevance_score: float = Field(default=0.5, ge=0.0, le=1.0)


class Alert(BaseModel):
    """An alert generated from detected events."""

    id: str = Field(default="", description="Auto-generated alert ID")
    competitor_id: str
    severity: Severity
    title: str
    body: str
    source_event_type: str = Field(
        ..., description="Type of event that triggered: web_change | price_change | news"
    )
    created_at: datetime = Field(default_factory=datetime.utcnow)
    notified: bool = False
