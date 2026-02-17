"""AlertAgent -- classify, deduplicate, and notify on incoming CI events."""

from __future__ import annotations

import uuid
from typing import Any

from ci_hub.agents.base import BaseAgent, BaseSubAgent
from ci_hub.agents.alerts.sub_agents.classifier import ClassifierSubAgent
from ci_hub.agents.alerts.sub_agents.deduplicator import DeduplicatorSubAgent
from ci_hub.agents.alerts.sub_agents.notifier import NotifierSubAgent
from ci_hub.config import Settings
from ci_hub.schemas.events import Alert, Severity, WebChange, PriceChange, NewsItem
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)


def _web_change_to_event(wc: dict[str, Any]) -> dict[str, Any]:
    return {"type": "web_change", **wc}


def _price_change_to_event(pc: dict[str, Any]) -> dict[str, Any]:
    return {"type": "price_change", **pc}


def _news_item_to_event(ni: dict[str, Any]) -> dict[str, Any]:
    return {"type": "news", **ni}


class AlertAgent(BaseAgent):
    """Top-level alert agent: classify -> deduplicate -> notify.

    ``execute()`` accepts a dict with keys:
        - ``web_changes``  : list[dict]  (WebChange-shaped dicts)
        - ``price_changes`` : list[dict]  (PriceChange-shaped dicts)
        - ``news_items``    : list[dict]  (NewsItem-shaped dicts)

    Returns ``{"alerts": list[dict]}`` -- the final deduplicated, notified alerts.
    """

    name: str = "alert_agent"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)

    # ------------------------------------------------------------------
    # Sub-agent wiring
    # ------------------------------------------------------------------

    def _init_sub_agents(self) -> None:
        self.sub_agents: dict[str, BaseSubAgent] = {
            "classifier": ClassifierSubAgent(self.settings, self.llm),
            "deduplicator": DeduplicatorSubAgent(self.settings, self.llm),
            "notifier": NotifierSubAgent(self.settings, self.llm),
        }

    @property
    def _classifier(self) -> ClassifierSubAgent:
        return self.sub_agents["classifier"]  # type: ignore[return-value]

    @property
    def _deduplicator(self) -> DeduplicatorSubAgent:
        return self.sub_agents["deduplicator"]  # type: ignore[return-value]

    @property
    def _notifier(self) -> NotifierSubAgent:
        return self.sub_agents["notifier"]  # type: ignore[return-value]

    # ------------------------------------------------------------------
    # Pipeline
    # ------------------------------------------------------------------

    def _collect_events(self, input_data: dict[str, Any]) -> list[dict[str, Any]]:
        """Normalise heterogeneous event lists into a flat list of event dicts."""
        events: list[dict[str, Any]] = []
        for wc in input_data.get("web_changes", []):
            events.append(_web_change_to_event(wc))
        for pc in input_data.get("price_changes", []):
            events.append(_price_change_to_event(pc))
        for ni in input_data.get("news_items", []):
            events.append(_news_item_to_event(ni))
        return events

    async def execute(self, input_data: Any) -> dict[str, Any]:
        """Run the classify -> deduplicate -> notify pipeline."""
        data: dict[str, Any] = input_data
        events = self._collect_events(data)

        if not events:
            log.info("no_events_to_process")
            return {"alerts": []}

        log.info("alert_pipeline_start", event_count=len(events))

        # Step 1: Classify each event into an Alert with severity
        alerts: list[Alert] = await self._classifier.execute_batch(events)

        # Assign IDs
        for alert in alerts:
            if not alert.id:
                alert.id = uuid.uuid4().hex[:12]

        log.info("classification_complete", alert_count=len(alerts))

        # Step 2: Deduplicate (operates on the full list)
        alerts = await self._deduplicator.execute(alerts)
        log.info("dedup_complete", alert_count=len(alerts))

        # Step 3: Notify (fan-out per alert)
        notification_results = await self._notifier.execute_batch(alerts)
        log.info(
            "notification_complete",
            notified=sum(1 for a in alerts if a.notified),
            total=len(alerts),
        )

        return {"alerts": [alert.model_dump(mode="json") for alert in alerts]}
