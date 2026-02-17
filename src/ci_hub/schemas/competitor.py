"""Competitor and monitoring configuration schemas."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, HttpUrl


class MonitoringFrequency(StrEnum):
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"


class MonitoringConfig(BaseModel):
    """Per-competitor monitoring settings."""

    watch_urls: list[HttpUrl] = Field(default_factory=list)
    pricing_urls: list[HttpUrl] = Field(default_factory=list)
    news_keywords: list[str] = Field(default_factory=list)
    rss_feeds: list[HttpUrl] = Field(default_factory=list)
    frequency: MonitoringFrequency = MonitoringFrequency.HOURLY


class Competitor(BaseModel):
    """A monitored competitor."""

    id: str = Field(..., description="Unique slug, e.g. 'acme-corp'")
    name: str
    domain: str = Field(..., description="Primary domain, e.g. 'acme.com'")
    description: str = ""
    monitoring: MonitoringConfig = Field(default_factory=MonitoringConfig)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
