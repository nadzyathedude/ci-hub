"""Slack webhook notification sender."""

from __future__ import annotations

import httpx

from ci_hub.schemas.events import Alert, Severity
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)


class SlackNotifier:
    """Sends alerts to Slack via incoming webhook."""

    def __init__(self, webhook_url: str) -> None:
        self._webhook_url = webhook_url

    async def send_alert(self, alert: Alert) -> bool:
        if not self._webhook_url:
            log.warning("slack_webhook_not_configured")
            return False

        emoji = {
            Severity.CRITICAL: ":rotating_light:",
            Severity.HIGH: ":warning:",
            Severity.MEDIUM: ":information_source:",
            Severity.LOW: ":white_circle:",
            Severity.INFO: ":speech_balloon:",
        }.get(alert.severity, ":bell:")

        payload = {
            "text": f"{emoji} *[{alert.severity.upper()}]* {alert.title}",
            "blocks": [
                {
                    "type": "header",
                    "text": {
                        "type": "plain_text",
                        "text": f"{emoji} {alert.title}",
                    },
                },
                {
                    "type": "section",
                    "fields": [
                        {"type": "mrkdwn", "text": f"*Severity:* {alert.severity}"},
                        {"type": "mrkdwn", "text": f"*Competitor:* {alert.competitor_id}"},
                        {"type": "mrkdwn", "text": f"*Source:* {alert.source_event_type}"},
                    ],
                },
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": alert.body},
                },
            ],
        }

        async with httpx.AsyncClient() as client:
            resp = await client.post(self._webhook_url, json=payload, timeout=10)
            if resp.status_code == 200:
                log.info("slack_alert_sent", alert_id=alert.id)
                return True
            log.error("slack_send_failed", status=resp.status_code)
            return False
