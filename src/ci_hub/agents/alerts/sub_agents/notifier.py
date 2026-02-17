"""NotifierSubAgent -- route alerts by severity to the appropriate channels."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import aiohttp

from ci_hub.agents.base import BaseSubAgent
from ci_hub.config import Settings
from ci_hub.schemas.events import Alert, Severity
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"


@dataclass
class NotificationResult:
    """Tracks which channels were notified for a single alert."""

    alert_title: str
    severity: Severity
    channels: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class NotifierSubAgent(BaseSubAgent):
    """Route an Alert to notification channels based on severity.

    Routing rules:
        CRITICAL -> Telegram + Slack
        HIGH     -> Slack
        MEDIUM   -> email (logged; integration point for SMTP/SES)
        LOW/INFO -> log only
    """

    name: str = "notifier"
    parent_agent: str = "alert_agent"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)
        self._slack_webhook = settings.slack_webhook_url
        self._telegram_token = settings.telegram_bot_token
        self._telegram_chat_id = settings.telegram_chat_id

    # ------------------------------------------------------------------
    # Channel senders
    # ------------------------------------------------------------------

    async def _send_slack(self, alert: Alert) -> None:
        if not self._slack_webhook:
            log.warning("slack_webhook_not_configured")
            return

        payload = {
            "text": f":rotating_light: *[{alert.severity.value.upper()}]* {alert.title}",
            "blocks": [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": (
                            f"*[{alert.severity.value.upper()}]* {alert.title}\n"
                            f"Competitor: `{alert.competitor_id}`\n"
                            f"Source: _{alert.source_event_type}_\n\n"
                            f"{alert.body}"
                        ),
                    },
                },
            ],
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                self._slack_webhook,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
        log.info("slack_sent", title=alert.title)

    async def _send_telegram(self, alert: Alert) -> None:
        if not self._telegram_token or not self._telegram_chat_id:
            log.warning("telegram_not_configured")
            return

        text = (
            f"{'*' * 3} [{alert.severity.value.upper()}] {'*' * 3}\n"
            f"{alert.title}\n\n"
            f"Competitor: {alert.competitor_id}\n"
            f"Source: {alert.source_event_type}\n\n"
            f"{alert.body}"
        )
        url = _TELEGRAM_API.format(token=self._telegram_token)
        payload = {
            "chat_id": self._telegram_chat_id,
            "text": text,
            "parse_mode": "Markdown",
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
        log.info("telegram_sent", title=alert.title)

    async def _send_email(self, alert: Alert) -> None:
        """Placeholder for email delivery (SMTP / SES integration point)."""
        log.info(
            "email_alert",
            severity=alert.severity.value,
            title=alert.title,
            competitor=alert.competitor_id,
            body=alert.body[:200],
        )

    # ------------------------------------------------------------------
    # Core execute
    # ------------------------------------------------------------------

    async def execute(self, input_data: Any) -> NotificationResult:
        """Route a single Alert to the appropriate channels."""
        alert: Alert = input_data
        result = NotificationResult(
            alert_title=alert.title,
            severity=alert.severity,
        )

        senders: list[tuple[str, Any]] = []

        if alert.severity == Severity.CRITICAL:
            senders = [
                ("telegram", self._send_telegram),
                ("slack", self._send_slack),
            ]
        elif alert.severity == Severity.HIGH:
            senders = [("slack", self._send_slack)]
        elif alert.severity == Severity.MEDIUM:
            senders = [("email", self._send_email)]
        else:
            # LOW / INFO -- log only
            log.info(
                "alert_logged",
                severity=alert.severity.value,
                title=alert.title,
                competitor=alert.competitor_id,
            )
            result.channels.append("log")
            alert.notified = True
            return result

        for channel_name, sender in senders:
            try:
                await sender(alert)
                result.channels.append(channel_name)
            except Exception as exc:
                msg = f"{channel_name}: {exc}"
                result.errors.append(msg)
                log.error("notification_failed", channel=channel_name, error=str(exc))

        if result.channels:
            alert.notified = True

        return result
