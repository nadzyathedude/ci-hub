"""Telegram Bot API notification sender."""

from __future__ import annotations

import httpx

from ci_hub.schemas.events import Alert, Severity
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_TELEGRAM_API = "https://api.telegram.org"


class TelegramNotifier:
    """Sends alerts to Telegram via Bot API."""

    def __init__(self, bot_token: str, chat_id: str) -> None:
        self._bot_token = bot_token
        self._chat_id = chat_id

    async def send_alert(self, alert: Alert) -> bool:
        if not self._bot_token or not self._chat_id:
            log.warning("telegram_not_configured")
            return False

        emoji = {
            Severity.CRITICAL: "\U0001f6a8",
            Severity.HIGH: "\u26a0\ufe0f",
            Severity.MEDIUM: "\u2139\ufe0f",
            Severity.LOW: "\u26aa",
            Severity.INFO: "\U0001f4ac",
        }.get(alert.severity, "\U0001f514")

        text = (
            f"{emoji} <b>[{alert.severity.upper()}]</b> {alert.title}\n\n"
            f"<b>Competitor:</b> {alert.competitor_id}\n"
            f"<b>Source:</b> {alert.source_event_type}\n\n"
            f"{alert.body}"
        )

        url = f"{_TELEGRAM_API}/bot{self._bot_token}/sendMessage"
        payload = {
            "chat_id": self._chat_id,
            "text": text,
            "parse_mode": "HTML",
        }

        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload, timeout=10)
            if resp.status_code == 200:
                log.info("telegram_alert_sent", alert_id=alert.id)
                return True
            log.error("telegram_send_failed", status=resp.status_code)
            return False
