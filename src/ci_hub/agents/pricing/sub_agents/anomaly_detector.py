"""AnomalyDetectorSubAgent — Z-score vs 30-day rolling average."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from pydantic import BaseModel

from ci_hub.agents.base import BaseSubAgent
from ci_hub.config import Settings
from ci_hub.schemas.events import PriceChange
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_DEFAULT_Z_THRESHOLD = 2.0
_MIN_HISTORY_POINTS = 3


class AnomalyInput(BaseModel):
    """Input for anomaly detection on a single price point."""

    competitor_id: str
    plan_name: str
    new_price_usd_monthly: float


class AnomalyResult(BaseModel):
    """Result of anomaly detection for a single price point."""

    competitor_id: str
    plan_name: str
    new_price: float
    rolling_mean: float | None = None
    rolling_std: float | None = None
    z_score: float | None = None
    is_anomaly: bool = False
    price_change: PriceChange | None = None


class AnomalyDetectorSubAgent(BaseSubAgent):
    """Detect anomalous price changes using Z-score against a rolling window."""

    name: str = "anomaly_detector"
    parent_agent: str = "pricing"

    def __init__(
        self,
        settings: Settings,
        llm: LiteLLMWrapper,
        *,
        z_threshold: float = _DEFAULT_Z_THRESHOLD,
        price_history: dict[str, list[float]] | None = None,
    ) -> None:
        super().__init__(settings, llm)
        self._z_threshold = z_threshold
        # keyed by "{competitor_id}::{plan_name}" -> last 30 price observations
        self._history: dict[str, list[float]] = defaultdict(list)
        if price_history:
            self._history.update(price_history)

    async def execute(self, input_data: Any) -> AnomalyResult:
        """Evaluate whether a price point is anomalous.

        Args:
            input_data: An ``AnomalyInput`` (or compatible dict).

        Returns:
            ``AnomalyResult`` with Z-score and an optional ``PriceChange``.
        """
        if isinstance(input_data, dict):
            input_data = AnomalyInput(**input_data)

        key = f"{input_data.competitor_id}::{input_data.plan_name}"
        history = self._history[key]

        result = self._compute_zscore(
            input_data, history
        )

        # Append new observation and trim to 30-day window
        history.append(input_data.new_price_usd_monthly)
        if len(history) > 30:
            self._history[key] = history[-30:]

        if result.is_anomaly:
            log.info(
                "price_anomaly_detected",
                competitor=input_data.competitor_id,
                plan=input_data.plan_name,
                z_score=result.z_score,
                new_price=result.new_price,
                rolling_mean=result.rolling_mean,
            )

        return result

    def _compute_zscore(
        self,
        input_data: AnomalyInput,
        history: list[float],
    ) -> AnomalyResult:
        new_price = input_data.new_price_usd_monthly

        if len(history) < _MIN_HISTORY_POINTS:
            return AnomalyResult(
                competitor_id=input_data.competitor_id,
                plan_name=input_data.plan_name,
                new_price=new_price,
                is_anomaly=False,
            )

        mean = sum(history) / len(history)
        variance = sum((x - mean) ** 2 for x in history) / len(history)
        std = math.sqrt(variance)

        if std == 0:
            is_anomaly = new_price != mean
            z_score = float("inf") if is_anomaly else 0.0
        else:
            z_score = (new_price - mean) / std
            is_anomaly = abs(z_score) >= self._z_threshold

        old_price = history[-1] if history else None
        change_pct = (
            ((new_price - old_price) / old_price * 100.0)
            if old_price and old_price != 0
            else None
        )

        price_change: PriceChange | None = None
        if is_anomaly:
            price_change = PriceChange(
                competitor_id=input_data.competitor_id,
                plan_name=input_data.plan_name,
                old_price=old_price,
                new_price=new_price,
                currency="USD",
                billing_period="monthly",
                change_pct=round(change_pct, 2) if change_pct is not None else None,
            )

        return AnomalyResult(
            competitor_id=input_data.competitor_id,
            plan_name=input_data.plan_name,
            new_price=new_price,
            rolling_mean=round(mean, 2),
            rolling_std=round(std, 4),
            z_score=round(z_score, 4) if not math.isinf(z_score) else z_score,
            is_anomaly=is_anomaly,
            price_change=price_change,
        )
