"""PricingAgent — orchestrates price extraction, normalization, and anomaly detection."""

from __future__ import annotations

from typing import Any

from ci_hub.agents.base import BaseAgent
from ci_hub.agents.pricing.sub_agents.anomaly_detector import (
    AnomalyDetectorSubAgent,
    AnomalyInput,
    AnomalyResult,
)
from ci_hub.agents.pricing.sub_agents.normalizer import (
    NormalizerSubAgent,
    NormalizationInput,
    NormalizedPrice,
)
from ci_hub.agents.pricing.sub_agents.price_extractor import (
    ExtractionInput,
    ExtractedPrice,
    PriceExtractorSubAgent,
)
from ci_hub.config import Settings
from ci_hub.schemas.competitor import Competitor
from ci_hub.schemas.events import PriceChange
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)


class PricingAgent(BaseAgent):
    """Extract -> Normalize -> Detect anomalies across competitor pricing pages."""

    name: str = "pricing"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)

    def _init_sub_agents(self) -> None:
        self.sub_agents["extractor"] = PriceExtractorSubAgent(self.settings, self.llm)
        self.sub_agents["normalizer"] = NormalizerSubAgent(self.settings, self.llm)
        self.sub_agents["anomaly_detector"] = AnomalyDetectorSubAgent(self.settings, self.llm)

    async def execute(self, input_data: Any) -> dict[str, Any]:
        """Run the full pricing pipeline.

        Args:
            input_data: A list of ``Competitor`` objects to analyse.

        Returns:
            Dict with ``"price_changes"`` — a list of detected ``PriceChange`` events.
        """
        competitors: list[Competitor] = (
            input_data if isinstance(input_data, list) else [input_data]
        )

        extractor: PriceExtractorSubAgent = self.sub_agents["extractor"]  # type: ignore[assignment]
        normalizer: NormalizerSubAgent = self.sub_agents["normalizer"]  # type: ignore[assignment]
        detector: AnomalyDetectorSubAgent = self.sub_agents["anomaly_detector"]  # type: ignore[assignment]

        # ---- Step 1: Extract prices from every pricing URL ----
        extraction_inputs: list[ExtractionInput] = []
        for comp in competitors:
            for url in comp.monitoring.pricing_urls:
                page_content = await self._fetch_page(str(url))
                if not page_content:
                    continue
                extraction_inputs.append(
                    ExtractionInput(
                        competitor_id=comp.id,
                        url=url,
                        page_content=page_content,
                    )
                )

        raw_prices_nested: list[list[ExtractedPrice]] = await extractor.execute_batch(
            extraction_inputs
        )

        # Flatten and tag with competitor_id from the corresponding input
        extraction_pairs: list[tuple[str, ExtractedPrice]] = []
        for inp, prices in zip(extraction_inputs, raw_prices_nested):
            if isinstance(prices, list):
                for p in prices:
                    extraction_pairs.append((inp.competitor_id, p))

        log.info("extraction_complete", total_prices=len(extraction_pairs))

        if not extraction_pairs:
            return {"price_changes": []}

        # ---- Step 2: Normalize to USD / monthly ----
        norm_inputs = [
            NormalizationInput(
                competitor_id=cid,
                plan_name=ep.plan_name,
                amount=ep.amount,
                currency=ep.currency,
                billing_period=ep.billing_period,
            )
            for cid, ep in extraction_pairs
        ]
        normalized: list[NormalizedPrice] = await normalizer.execute_batch(norm_inputs)

        log.info("normalization_complete", count=len(normalized))

        # ---- Step 3: Anomaly detection ----
        anomaly_inputs = [
            AnomalyInput(
                competitor_id=np.competitor_id,
                plan_name=np.plan_name,
                new_price_usd_monthly=np.normalized_amount_usd_monthly,
            )
            for np in normalized
        ]
        results: list[AnomalyResult] = await detector.execute_batch(anomaly_inputs)

        price_changes: list[PriceChange] = [
            r.price_change for r in results if r.is_anomaly and r.price_change is not None
        ]

        log.info(
            "pricing_pipeline_done",
            competitors=len(competitors),
            anomalies=len(price_changes),
        )

        return {"price_changes": price_changes}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    async def _fetch_page(url: str) -> str:
        """Fetch page content for a pricing URL.

        In production, this delegates to the scraper service / httpx client.
        Placeholder returns empty string so the pipeline is runnable end-to-end.
        """
        # TODO: integrate with ci_hub.utils.scraper or an HTTP client pool
        log.debug("fetch_page_placeholder", url=url)
        return ""
