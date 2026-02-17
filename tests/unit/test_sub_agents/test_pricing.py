"""Tests for Pricing sub-agents."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from ci_hub.agents.pricing.sub_agents.anomaly_detector import (
    AnomalyDetectorSubAgent,
    AnomalyInput,
)
from ci_hub.agents.pricing.sub_agents.normalizer import (
    NormalizationInput,
    NormalizerSubAgent,
)
from ci_hub.agents.pricing.sub_agents.price_extractor import PriceExtractorSubAgent
from ci_hub.config import Settings
from ci_hub.utils.llm import LiteLLMWrapper


@pytest.fixture
def settings():
    return Settings()


@pytest.fixture
def mock_llm(settings):
    llm = LiteLLMWrapper(settings.llm)
    llm.acomplete = AsyncMock(
        return_value='[{"plan_name": "Pro", "price": 29.99, "currency": "USD", "billing_period": "monthly"}]'
    )
    return llm


class TestPriceExtractorSubAgent:
    @pytest.fixture
    def extractor(self, settings, mock_llm):
        return PriceExtractorSubAgent(settings, mock_llm)

    def test_name(self, extractor):
        assert extractor.name == "price_extractor"
        assert extractor.parent_agent == "pricing"


class TestNormalizerSubAgent:
    @pytest.fixture
    def normalizer(self, settings, mock_llm):
        return NormalizerSubAgent(settings, mock_llm)

    def test_name(self, normalizer):
        assert normalizer.name == "normalizer"

    async def test_execute_normalizes(self, normalizer):
        input_data = NormalizationInput(
            competitor_id="acme",
            plan_name="Pro",
            amount=299.0,
            currency="USD",
            billing_period="yearly",
        )
        result = await normalizer.execute(input_data)
        assert result is not None


class TestAnomalyDetectorSubAgent:
    @pytest.fixture
    def detector(self, settings, mock_llm):
        return AnomalyDetectorSubAgent(settings, mock_llm)

    def test_name(self, detector):
        assert detector.name == "anomaly_detector"

    async def test_execute_detects(self, detector):
        input_data = AnomalyInput(
            competitor_id="acme",
            plan_name="Pro",
            new_price_usd_monthly=34.99,
        )
        result = await detector.execute(input_data)
        assert result is not None
