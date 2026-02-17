"""SectionWriterSubAgent — LLM-powered writer for each digest section."""

from __future__ import annotations

from typing import Any

from ci_hub.agents.base import BaseSubAgent
from ci_hub.schemas.digest import DigestSection, SectionType
from ci_hub.schemas.events import NewsItem, PriceChange, WebChange
from ci_hub.schemas.analysis import CompetitorComparison, TrendAnalysis
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_SECTION_CONFIGS: dict[SectionType, dict[str, Any]] = {
    SectionType.EXECUTIVE_SUMMARY: {
        "title": "Executive Summary",
        "order": 0,
        "prompt": (
            "Write a concise executive summary (3-5 paragraphs) of this week's "
            "competitive intelligence. Highlight the most important changes, pricing "
            "moves, product updates, and strategic shifts. Use bullet points for key "
            "takeaways at the end."
        ),
    },
    SectionType.PRICING: {
        "title": "Pricing Intelligence",
        "order": 1,
        "prompt": (
            "Analyze the following pricing changes detected this week. For each change, "
            "explain the business implications: who benefits, who is at risk, and what "
            "it signals about the competitor's strategy. Include a summary table in "
            "Markdown at the end."
        ),
    },
    SectionType.PRODUCT: {
        "title": "Product & Feature Updates",
        "order": 2,
        "prompt": (
            "Summarize the product and feature changes detected on competitor websites "
            "this week. Group by competitor. For each change, explain its significance "
            "and potential impact on the competitive landscape."
        ),
    },
    SectionType.NEWS: {
        "title": "News & Market Signals",
        "order": 3,
        "prompt": (
            "Write a news roundup from the collected articles this week. Group by "
            "theme (funding, partnerships, launches, leadership, regulation). "
            "Provide brief analysis of what each piece of news means competitively."
        ),
    },
    SectionType.TRENDS: {
        "title": "Trends & Strategic Outlook",
        "order": 4,
        "prompt": (
            "Synthesize the trend analyses and competitor comparisons into a strategic "
            "outlook. Identify emerging patterns, opportunities to exploit, and threats "
            "to monitor. End with 3-5 actionable recommendations."
        ),
    },
}

_SYSTEM_PROMPT = """\
You are a senior competitive intelligence analyst writing a section of a weekly \
digest report. Write in clear, professional Markdown. Be data-driven and concise. \
Do not invent facts; only reference data provided in the context."""


class SectionWriterSubAgent(BaseSubAgent):
    """Write a single digest section using LLM, given the relevant data slice."""

    name: str = "section_writer"
    parent_agent: str = "digest_agent"

    async def execute(self, input_data: Any) -> DigestSection:
        """Generate one DigestSection.

        ``input_data`` is a dict with keys:
        - ``section_type``: SectionType
        - ``web_changes``: list[WebChange]
        - ``price_changes``: list[PriceChange]
        - ``news_items``: list[NewsItem]
        - ``trend_analyses``: list[TrendAnalysis]
        - ``comparisons``: list[CompetitorComparison]
        """
        section_type: SectionType = input_data["section_type"]
        config = _SECTION_CONFIGS[section_type]

        context_block = self._build_context(input_data, section_type)
        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"{config['prompt']}\n\n"
                    f"--- DATA ---\n{context_block}"
                ),
            },
        ]

        try:
            content_md = await self.call_llm(messages, temperature=0.3)
        except Exception as exc:
            log.error("section_writer_llm_error", section=section_type, error=str(exc))
            content_md = f"*Section generation failed: {exc}*"

        return DigestSection(
            section_type=section_type,
            title=config["title"],
            content_markdown=content_md,
            order=config["order"],
        )

    # ------------------------------------------------------------------
    # Context builders
    # ------------------------------------------------------------------

    @staticmethod
    def _build_context(data: dict[str, Any], section_type: SectionType) -> str:
        """Assemble a text block with relevant data for the given section."""
        parts: list[str] = []

        if section_type in (SectionType.EXECUTIVE_SUMMARY, SectionType.PRODUCT):
            for wc in data.get("web_changes", []):
                parts.append(
                    f"[WebChange] {wc.competitor_id}: {wc.change_type} — {wc.summary}"
                )

        if section_type in (SectionType.EXECUTIVE_SUMMARY, SectionType.PRICING):
            for pc in data.get("price_changes", []):
                old = f"${pc.old_price}" if pc.old_price is not None else "N/A"
                parts.append(
                    f"[PriceChange] {pc.competitor_id}: {pc.plan_name} "
                    f"{old} -> ${pc.new_price} ({pc.currency}, {pc.billing_period})"
                )

        if section_type in (SectionType.EXECUTIVE_SUMMARY, SectionType.NEWS):
            for ni in data.get("news_items", []):
                parts.append(
                    f"[News] {ni.competitor_id}: {ni.title} "
                    f"(source={ni.source}, sentiment={ni.sentiment})"
                )

        if section_type in (SectionType.EXECUTIVE_SUMMARY, SectionType.TRENDS):
            for ta in data.get("trend_analyses", []):
                patterns = "; ".join(ta.patterns) if ta.patterns else "none"
                parts.append(
                    f"[Trend] {ta.competitor_id} ({ta.period}): patterns={patterns}"
                )
            for cc in data.get("comparisons", []):
                parts.append(f"[Comparison] {', '.join(cc.competitors)}: {cc.narrative}")

        return "\n".join(parts) if parts else "(no data available)"
