"""Tests for all Pydantic schemas."""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from ci_hub.schemas.analysis import (
    AnalystSubState,
    CompetitorComparison,
    RAGChunk,
    TrendAnalysis,
)
from ci_hub.schemas.competitor import Competitor, MonitoringConfig, MonitoringFrequency
from ci_hub.schemas.digest import DigestSection, SectionType, WeeklyDigest
from ci_hub.schemas.events import (
    Alert,
    ChangeType,
    NewsItem,
    PriceChange,
    Sentiment,
    Severity,
    WebChange,
)


class TestCompetitorSchemas:
    def test_competitor_minimal(self):
        c = Competitor(id="test", name="Test Co", domain="test.com")
        assert c.id == "test"
        assert c.description == ""
        assert c.monitoring.frequency == MonitoringFrequency.HOURLY

    def test_competitor_full(self, sample_competitor):
        assert sample_competitor.id == "acme-corp"
        assert len(sample_competitor.monitoring.watch_urls) == 1
        assert len(sample_competitor.monitoring.news_keywords) == 2

    def test_monitoring_config_defaults(self):
        mc = MonitoringConfig()
        assert mc.watch_urls == []
        assert mc.frequency == MonitoringFrequency.HOURLY

    def test_competitor_serialization(self, sample_competitor):
        data = sample_competitor.model_dump()
        restored = Competitor.model_validate(data)
        assert restored.id == sample_competitor.id


class TestEventSchemas:
    def test_web_change(self):
        wc = WebChange(
            competitor_id="acme",
            url="https://acme.com/products",
            change_type=ChangeType.PRODUCT,
            summary="New feature added",
        )
        assert wc.severity == Severity.MEDIUM
        assert wc.change_type == ChangeType.PRODUCT

    def test_price_change(self):
        pc = PriceChange(
            competitor_id="acme",
            plan_name="Pro",
            old_price=29.99,
            new_price=34.99,
            change_pct=16.7,
        )
        assert pc.currency == "USD"
        assert pc.billing_period == "monthly"

    def test_news_item(self):
        ni = NewsItem(
            competitor_id="acme",
            title="Acme raises $50M",
            url="https://techcrunch.com/acme",
            source="TechCrunch",
            published_at=datetime.utcnow(),
            relevance_score=0.9,
        )
        assert ni.sentiment == Sentiment.NEUTRAL

    def test_news_item_relevance_bounds(self):
        with pytest.raises(ValidationError):
            NewsItem(
                competitor_id="acme",
                title="Bad",
                url="https://example.com",
                source="test",
                published_at=datetime.utcnow(),
                relevance_score=1.5,
            )

    def test_alert(self):
        a = Alert(
            competitor_id="acme",
            severity=Severity.CRITICAL,
            title="Major price change",
            body="Pro plan increased by 15%",
            source_event_type="price_change",
        )
        assert not a.notified
        assert a.severity == Severity.CRITICAL


class TestAnalysisSchemas:
    def test_rag_chunk(self):
        chunk = RAGChunk(
            id="chunk-1",
            text="Some content",
            competitor_id="acme",
            agent="web_watcher",
            score=0.85,
        )
        assert chunk.agent == "web_watcher"

    def test_trend_analysis(self):
        ta = TrendAnalysis(
            competitor_id="acme",
            patterns=["Aggressive pricing"],
            opportunities=["Market gap in SMB"],
            threats=["Expanding into our segment"],
            confidence=0.8,
        )
        assert ta.confidence == 0.8
        assert ta.period == "7d"

    def test_trend_analysis_confidence_bounds(self):
        with pytest.raises(ValidationError):
            TrendAnalysis(competitor_id="acme", confidence=1.5)

    def test_competitor_comparison(self):
        cc = CompetitorComparison(
            competitors=["acme", "globex"],
            matrix={
                "acme": {"pricing": "aggressive", "features": "comprehensive"},
                "globex": {"pricing": "premium", "features": "limited"},
            },
            narrative="Acme leads on price-to-value ratio.",
        )
        assert len(cc.competitors) == 2
        assert "pricing" in cc.dimensions

    def test_analyst_sub_state(self):
        state: AnalystSubState = {
            "query": "Compare pricing",
            "competitor_ids": ["acme"],
            "rag_chunks": [],
            "retry_count": 0,
        }
        assert state["retry_count"] == 0


class TestDigestSchemas:
    def test_digest_section(self):
        ds = DigestSection(
            section_type=SectionType.EXECUTIVE_SUMMARY,
            title="Executive Summary",
            content_markdown="# Summary\nAll quiet.",
            order=0,
        )
        assert ds.charts == []

    def test_weekly_digest(self, sample_period):
        start, end = sample_period
        wd = WeeklyDigest(
            id="digest-2024-w01",
            period_start=start,
            period_end=end,
            competitors=["acme", "globex"],
            sections=[
                DigestSection(
                    section_type=SectionType.EXECUTIVE_SUMMARY,
                    title="Executive Summary",
                    content_markdown="# Summary",
                    order=0,
                ),
            ],
        )
        assert len(wd.sections) == 1
        assert wd.pdf_path is None

    def test_weekly_digest_serialization(self, sample_period):
        start, end = sample_period
        wd = WeeklyDigest(
            period_start=start,
            period_end=end,
        )
        data = wd.model_dump()
        restored = WeeklyDigest.model_validate(data)
        assert restored.period_start == wd.period_start
