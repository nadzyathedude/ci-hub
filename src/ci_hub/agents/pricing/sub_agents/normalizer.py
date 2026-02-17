"""NormalizerSubAgent — currency conversion and billing period standardization."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from ci_hub.agents.base import BaseSubAgent
from ci_hub.config import Settings
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

# Static fallback rates (USD base). In production, inject a live FX service.
_DEFAULT_FX_RATES: dict[str, float] = {
    "USD": 1.0,
    "EUR": 1.08,
    "GBP": 1.27,
    "CAD": 0.74,
    "AUD": 0.65,
    "JPY": 0.0067,
    "CHF": 1.13,
    "BRL": 0.20,
    "INR": 0.012,
}

_PERIOD_MULTIPLIERS: dict[str, float] = {
    "monthly": 1.0,
    "yearly": 1.0 / 12.0,
    "weekly": 52.0 / 12.0,
    "one-time": 1.0,
}


class NormalizedPrice(BaseModel):
    """Price normalized to USD / monthly."""

    competitor_id: str
    plan_name: str
    original_amount: float
    original_currency: str
    original_period: str
    normalized_amount_usd_monthly: float


class NormalizationInput(BaseModel):
    """Input to the normalizer for a single price point."""

    competitor_id: str
    plan_name: str
    amount: float
    currency: str
    billing_period: str


class NormalizerSubAgent(BaseSubAgent):
    """Convert extracted prices to a common base: USD per month."""

    name: str = "normalizer"
    parent_agent: str = "pricing"

    def __init__(
        self,
        settings: Settings,
        llm: LiteLLMWrapper,
        *,
        fx_rates: dict[str, float] | None = None,
    ) -> None:
        super().__init__(settings, llm)
        self._fx_rates = fx_rates or _DEFAULT_FX_RATES

    async def execute(self, input_data: Any) -> NormalizedPrice:
        """Normalize a single price to USD/monthly.

        Args:
            input_data: A ``NormalizationInput`` (or compatible dict).

        Returns:
            ``NormalizedPrice`` with the converted amount.
        """
        if isinstance(input_data, dict):
            input_data = NormalizationInput(**input_data)

        usd_amount = self._to_usd(input_data.amount, input_data.currency)
        monthly_amount = self._to_monthly(usd_amount, input_data.billing_period)

        normalized = NormalizedPrice(
            competitor_id=input_data.competitor_id,
            plan_name=input_data.plan_name,
            original_amount=input_data.amount,
            original_currency=input_data.currency,
            original_period=input_data.billing_period,
            normalized_amount_usd_monthly=round(monthly_amount, 2),
        )

        log.debug(
            "price_normalized",
            competitor=input_data.competitor_id,
            plan=input_data.plan_name,
            original=f"{input_data.amount} {input_data.currency}/{input_data.billing_period}",
            normalized_usd_monthly=normalized.normalized_amount_usd_monthly,
        )
        return normalized

    def _to_usd(self, amount: float, currency: str) -> float:
        rate = self._fx_rates.get(currency.upper())
        if rate is None:
            log.warning("unknown_currency_fallback", currency=currency)
            rate = 1.0
        return amount * rate

    @staticmethod
    def _to_monthly(amount: float, period: str) -> float:
        multiplier = _PERIOD_MULTIPLIERS.get(period.lower(), 1.0)
        return amount * multiplier
