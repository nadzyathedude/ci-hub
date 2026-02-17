"""Pydantic schemas — inter-agent data contracts."""

from ci_hub.schemas.analysis import (
    AnalystSubState,
    CompetitorComparison,
    RAGChunk,
    TrendAnalysis,
)
from ci_hub.schemas.competitor import Competitor, MonitoringConfig
from ci_hub.schemas.digest import DigestSection, WeeklyDigest
from ci_hub.schemas.events import Alert, NewsItem, PriceChange, WebChange

__all__ = [
    "Alert",
    "AnalystSubState",
    "Competitor",
    "CompetitorComparison",
    "DigestSection",
    "MonitoringConfig",
    "NewsItem",
    "PriceChange",
    "RAGChunk",
    "TrendAnalysis",
    "WebChange",
    "WeeklyDigest",
]
