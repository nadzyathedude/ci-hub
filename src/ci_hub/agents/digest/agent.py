"""DigestAgent — sequential pipeline that produces a weekly competitive intelligence digest."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from ci_hub.agents.base import BaseAgent
from ci_hub.agents.digest.sub_agents.chart_generator import ChartGeneratorSubAgent
from ci_hub.agents.digest.sub_agents.formatter import FormatterSubAgent
from ci_hub.agents.digest.sub_agents.pdf_renderer import PDFRendererSubAgent
from ci_hub.agents.digest.sub_agents.section_writer import SectionWriterSubAgent
from ci_hub.schemas.analysis import CompetitorComparison, TrendAnalysis
from ci_hub.schemas.digest import DigestSection, SectionType, WeeklyDigest
from ci_hub.schemas.events import NewsItem, PriceChange, WebChange
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)


class DigestAgent(BaseAgent):
    """Orchestrate the weekly digest pipeline.

    Sequential steps:
        1. Write sections (fan-out per section type via LLM)
        2. Generate charts (matplotlib)
        3. Format Markdown (assemble TOC, charts, styling)
        4. Render PDF (weasyprint)
    """

    name: str = "digest_agent"

    def _init_sub_agents(self) -> None:
        self.sub_agents["section_writer"] = SectionWriterSubAgent(self.settings, self.llm)
        self.sub_agents["chart_generator"] = ChartGeneratorSubAgent(self.settings, self.llm)
        self.sub_agents["formatter"] = FormatterSubAgent(self.settings, self.llm)
        self.sub_agents["pdf_renderer"] = PDFRendererSubAgent(self.settings, self.llm)

    async def execute(self, input_data: Any) -> dict[str, Any]:
        """Run the full digest pipeline.

        ``input_data`` is a dict with keys:
        - ``web_changes``: list[WebChange]
        - ``price_changes``: list[PriceChange]
        - ``news_items``: list[NewsItem]
        - ``analysis``: dict with ``trend_analyses`` and ``comparisons``
        - ``period_start``: datetime (optional)
        - ``period_end``: datetime (optional)
        - ``competitors``: list[str] (optional)
        - ``output_dir``: str | None (optional)
        """
        web_changes: list[WebChange] = input_data.get("web_changes", [])
        price_changes: list[PriceChange] = input_data.get("price_changes", [])
        news_items: list[NewsItem] = input_data.get("news_items", [])
        analysis: dict[str, Any] = input_data.get("analysis", {})
        trend_analyses: list[TrendAnalysis] = analysis.get("trend_analyses", [])
        comparisons: list[CompetitorComparison] = analysis.get("comparisons", [])

        now = datetime.now(timezone.utc)
        period_end: datetime = input_data.get("period_end", now)
        period_start: datetime = input_data.get("period_start", now - timedelta(days=7))
        competitors: list[str] = input_data.get("competitors", self._extract_competitors(
            web_changes, price_changes, news_items,
        ))

        log.info(
            "digest_pipeline_start",
            web_changes=len(web_changes),
            price_changes=len(price_changes),
            news_items=len(news_items),
            trends=len(trend_analyses),
            comparisons=len(comparisons),
        )

        # Shared data context for section writers.
        data_ctx = {
            "web_changes": web_changes,
            "price_changes": price_changes,
            "news_items": news_items,
            "trend_analyses": trend_analyses,
            "comparisons": comparisons,
        }

        # ------------------------------------------------------------------
        # Step 1: Write sections (fan-out across all section types)
        # ------------------------------------------------------------------
        writer: SectionWriterSubAgent = self.sub_agents["section_writer"]  # type: ignore[assignment]
        section_inputs = [
            {**data_ctx, "section_type": st} for st in SectionType
        ]
        sections: list[DigestSection] = await writer.execute_batch(section_inputs)
        log.info("digest_sections_written", count=len(sections))

        # ------------------------------------------------------------------
        # Step 2: Generate charts
        # ------------------------------------------------------------------
        chart_gen: ChartGeneratorSubAgent = self.sub_agents["chart_generator"]  # type: ignore[assignment]
        charts: dict[str, list[str]] = await chart_gen.execute({
            "price_changes": price_changes,
            "comparisons": comparisons,
        })

        # ------------------------------------------------------------------
        # Step 3: Format Markdown
        # ------------------------------------------------------------------
        formatter: FormatterSubAgent = self.sub_agents["formatter"]  # type: ignore[assignment]
        full_markdown: str = await formatter.execute({
            "sections": sections,
            "charts": charts,
            "period_start": period_start.strftime("%Y-%m-%d"),
            "period_end": period_end.strftime("%Y-%m-%d"),
            "competitors": competitors,
        })

        # ------------------------------------------------------------------
        # Step 4: Render PDF
        # ------------------------------------------------------------------
        renderer: PDFRendererSubAgent = self.sub_agents["pdf_renderer"]  # type: ignore[assignment]
        pdf_path: str = await renderer.execute({
            "markdown": full_markdown,
            "output_dir": input_data.get("output_dir"),
            "filename": f"digest_{period_end.strftime('%Y%m%d')}.pdf",
        })

        # ------------------------------------------------------------------
        # Assemble result
        # ------------------------------------------------------------------
        digest = WeeklyDigest(
            id=uuid.uuid4().hex[:12],
            period_start=period_start,
            period_end=period_end,
            competitors=competitors,
            sections=sections,
            full_markdown=full_markdown,
            pdf_path=pdf_path,
        )
        log.info("digest_pipeline_complete", digest_id=digest.id, pdf_path=pdf_path)

        return {"digest": digest}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_competitors(
        web_changes: list[WebChange],
        price_changes: list[PriceChange],
        news_items: list[NewsItem],
    ) -> list[str]:
        """Derive a unique sorted list of competitor IDs from input data."""
        ids: set[str] = set()
        for wc in web_changes:
            ids.add(wc.competitor_id)
        for pc in price_changes:
            ids.add(pc.competitor_id)
        for ni in news_items:
            ids.add(ni.competitor_id)
        return sorted(ids)
