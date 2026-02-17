"""ChartGeneratorSubAgent — matplotlib charts for price trends and comparisons."""

from __future__ import annotations

import base64
import io
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from ci_hub.agents.base import BaseSubAgent
from ci_hub.schemas.analysis import CompetitorComparison
from ci_hub.schemas.events import PriceChange
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_COLORS = [
    "#4C72B0", "#DD8452", "#55A868", "#C44E52",
    "#8172B3", "#937860", "#DA8BC3", "#8C8C8C",
]


class ChartGeneratorSubAgent(BaseSubAgent):
    """Generate base64-encoded PNG charts from structured data."""

    name: str = "chart_generator"
    parent_agent: str = "digest_agent"

    async def execute(self, input_data: Any) -> dict[str, list[str]]:
        """Generate charts and return mapping of section_type to base64 PNGs.

        ``input_data`` is a dict with keys:
        - ``price_changes``: list[PriceChange]
        - ``comparisons``: list[CompetitorComparison]
        """
        charts: dict[str, list[str]] = {"pricing": [], "trends": []}

        price_changes: list[PriceChange] = input_data.get("price_changes", [])
        comparisons: list[CompetitorComparison] = input_data.get("comparisons", [])

        if price_changes:
            chart = await self._price_trend_chart(price_changes)
            if chart:
                charts["pricing"].append(chart)

        if comparisons:
            for comp in comparisons:
                chart = await self._comparison_bar_chart(comp)
                if chart:
                    charts["trends"].append(chart)

        total = sum(len(v) for v in charts.values())
        log.info("charts_generated", count=total)
        return charts

    # ------------------------------------------------------------------
    # Chart builders
    # ------------------------------------------------------------------

    async def _price_trend_chart(self, changes: list[PriceChange]) -> str | None:
        """Bar chart showing old vs new prices grouped by competitor + plan."""
        try:
            labels: list[str] = []
            old_prices: list[float] = []
            new_prices: list[float] = []

            for pc in changes:
                labels.append(f"{pc.competitor_id}\n{pc.plan_name}")
                old_prices.append(pc.old_price if pc.old_price is not None else 0.0)
                new_prices.append(pc.new_price)

            if not labels:
                return None

            fig, ax = plt.subplots(figsize=(max(6, len(labels) * 1.5), 4))
            x = range(len(labels))
            width = 0.35
            ax.bar([i - width / 2 for i in x], old_prices, width, label="Previous", color=_COLORS[0], alpha=0.8)
            ax.bar([i + width / 2 for i in x], new_prices, width, label="Current", color=_COLORS[1], alpha=0.8)
            ax.set_xticks(list(x))
            ax.set_xticklabels(labels, fontsize=8)
            ax.set_ylabel("Price (USD)")
            ax.set_title("Price Changes This Week")
            ax.legend()
            ax.grid(axis="y", alpha=0.3)
            fig.tight_layout()

            return self._fig_to_base64(fig)
        except Exception as exc:
            log.warning("price_chart_error", error=str(exc))
            return None

    async def _comparison_bar_chart(self, comparison: CompetitorComparison) -> str | None:
        """Horizontal bar chart for competitor comparison matrix."""
        try:
            matrix = comparison.matrix
            competitors = [c for c in comparison.competitors if c in matrix]
            dimensions = comparison.dimensions

            if not competitors or not dimensions:
                return None

            # Convert text assessments to numeric scores for visualization.
            score_map = {"strong": 3, "moderate": 2, "weak": 1}
            scores: dict[str, list[float]] = {}
            for comp in competitors:
                comp_scores: list[float] = []
                for dim in dimensions:
                    text = matrix.get(comp, {}).get(dim, "moderate").lower()
                    score = score_map.get(text, 2)
                    # Allow numeric strings as well.
                    try:
                        score = float(text)
                    except (ValueError, TypeError):
                        pass
                    comp_scores.append(score)
                scores[comp] = comp_scores

            fig, ax = plt.subplots(figsize=(8, max(4, len(dimensions) * 0.6)))
            bar_height = 0.8 / max(len(competitors), 1)
            y_base = range(len(dimensions))

            for idx, comp in enumerate(competitors):
                offset = (idx - len(competitors) / 2 + 0.5) * bar_height
                y_positions = [y + offset for y in y_base]
                color = _COLORS[idx % len(_COLORS)]
                ax.barh(y_positions, scores[comp], bar_height, label=comp, color=color, alpha=0.8)

            ax.set_yticks(list(y_base))
            ax.set_yticklabels(dimensions)
            ax.set_xlabel("Score")
            ax.set_title("Competitor Comparison")
            ax.legend(loc="lower right", fontsize=8)
            ax.grid(axis="x", alpha=0.3)
            fig.tight_layout()

            return self._fig_to_base64(fig)
        except Exception as exc:
            log.warning("comparison_chart_error", error=str(exc))
            return None

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _fig_to_base64(fig: plt.Figure) -> str:
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150)
        plt.close(fig)
        buf.seek(0)
        return base64.b64encode(buf.read()).decode()
