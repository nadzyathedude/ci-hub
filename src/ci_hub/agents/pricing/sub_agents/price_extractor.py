"""PriceExtractorSubAgent — regex + LLM fallback for pricing pages."""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, HttpUrl

from ci_hub.agents.base import BaseSubAgent
from ci_hub.config import Settings
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

# Common pricing patterns: "$19.99/mo", "EUR 49 / month", "99,00 USD yearly"
_PRICE_RE = re.compile(
    r"(?P<currency>[€$£]|USD|EUR|GBP)?\s*"
    r"(?P<amount>[\d]{1,7}(?:[.,]\d{1,2})?)\s*"
    r"(?P<currency_after>USD|EUR|GBP|[€$£])?\s*"
    r"(?:/\s*)?(?P<period>mo(?:nth(?:ly)?)?|yr|year(?:ly)?|annual(?:ly)?|week(?:ly)?)?",
    re.IGNORECASE,
)

_CURRENCY_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP"}

_LLM_EXTRACTION_PROMPT = """\
Extract ALL pricing plans from the following page content.
Return a JSON array where each element has:
  - "plan_name": string
  - "amount": number
  - "currency": ISO 4217 code (e.g. "USD")
  - "billing_period": "monthly" | "yearly" | "weekly" | "one-time"

Only return the JSON array, no markdown fences or explanation.

Page content:
{content}
"""


class ExtractedPrice(BaseModel):
    """A single price point extracted from a page."""

    plan_name: str
    amount: float
    currency: str = "USD"
    billing_period: str = "monthly"


class ExtractionInput(BaseModel):
    """Input to the price extractor for a single URL."""

    competitor_id: str
    url: HttpUrl
    page_content: str


class PriceExtractorSubAgent(BaseSubAgent):
    """Extract pricing data from raw page content via regex, falling back to LLM."""

    name: str = "price_extractor"
    parent_agent: str = "pricing"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)
        self._min_regex_results = 1

    async def execute(self, input_data: Any) -> list[ExtractedPrice]:
        """Extract prices from a single page.

        Args:
            input_data: An ``ExtractionInput`` (or compatible dict).

        Returns:
            List of ``ExtractedPrice`` objects found on the page.
        """
        if isinstance(input_data, dict):
            input_data = ExtractionInput(**input_data)

        prices = self._extract_regex(input_data.page_content)
        if len(prices) >= self._min_regex_results:
            log.info(
                "regex_extraction_ok",
                competitor=input_data.competitor_id,
                url=str(input_data.url),
                count=len(prices),
            )
            return prices

        log.info(
            "regex_fallback_to_llm",
            competitor=input_data.competitor_id,
            url=str(input_data.url),
        )
        return await self._extract_llm(input_data.page_content)

    # ------------------------------------------------------------------
    # Regex extraction
    # ------------------------------------------------------------------

    def _extract_regex(self, content: str) -> list[ExtractedPrice]:
        results: list[ExtractedPrice] = []
        seen: set[tuple[float, str, str]] = set()

        for m in _PRICE_RE.finditer(content):
            raw_amount = m.group("amount").replace(",", ".")
            try:
                amount = float(raw_amount)
            except ValueError:
                continue
            if amount <= 0:
                continue

            cur_raw = m.group("currency") or m.group("currency_after") or "$"
            currency = _CURRENCY_SYMBOLS.get(cur_raw, cur_raw.upper())

            period_raw = (m.group("period") or "").lower()
            billing_period = self._normalize_period(period_raw)

            key = (amount, currency, billing_period)
            if key in seen:
                continue
            seen.add(key)

            results.append(
                ExtractedPrice(
                    plan_name="unknown",
                    amount=amount,
                    currency=currency,
                    billing_period=billing_period,
                )
            )

        return results

    @staticmethod
    def _normalize_period(raw: str) -> str:
        if not raw:
            return "monthly"
        if raw.startswith(("yr", "year", "annual")):
            return "yearly"
        if raw.startswith("week"):
            return "weekly"
        return "monthly"

    # ------------------------------------------------------------------
    # LLM fallback
    # ------------------------------------------------------------------

    async def _extract_llm(self, content: str) -> list[ExtractedPrice]:
        truncated = content[:8000]
        prompt = _LLM_EXTRACTION_PROMPT.format(content=truncated)
        raw = await self.call_llm(
            [{"role": "user", "content": prompt}],
            temperature=0.0,
        )

        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            log.warning("llm_extraction_json_error", raw_response=raw[:200])
            return []

        prices: list[ExtractedPrice] = []
        items = parsed if isinstance(parsed, list) else []
        for item in items:
            try:
                prices.append(ExtractedPrice(**item))
            except (TypeError, ValueError) as exc:
                log.debug("llm_extraction_item_skip", error=str(exc))
        return prices
