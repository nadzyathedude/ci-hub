"""Event consumer using Redis Streams XREADGROUP with XACK."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Callable, Coroutine

import redis.asyncio as aioredis

from ci_hub.config import RedisSettings
from ci_hub.event_bus.models import EventEnvelope
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

EventHandler = Callable[[EventEnvelope], Coroutine[Any, Any, None]]


class EventConsumer:
    """Consumes events from a Redis Stream consumer group."""

    def __init__(
        self,
        settings: RedisSettings,
        *,
        stream: str,
        group: str,
        consumer_name: str,
    ) -> None:
        self._client = aioredis.from_url(settings.url)
        self._stream = stream
        self._group = group
        self._consumer = consumer_name
        self._handlers: list[EventHandler] = []
        self._running = False

    def on_event(self, handler: EventHandler) -> None:
        self._handlers.append(handler)

    async def _ensure_group(self) -> None:
        try:
            await self._client.xgroup_create(
                self._stream, self._group, id="0", mkstream=True
            )
        except aioredis.ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise

    async def start(self, poll_interval_ms: int = 1000) -> None:
        """Start consuming events in a loop."""
        await self._ensure_group()
        self._running = True
        log.info(
            "consumer_started",
            stream=self._stream,
            group=self._group,
            consumer=self._consumer,
        )

        while self._running:
            messages = await self._client.xreadgroup(
                groupname=self._group,
                consumername=self._consumer,
                streams={self._stream: ">"},
                count=10,
                block=poll_interval_ms,
            )

            for _stream_name, entries in messages:
                for msg_id, fields in entries:
                    try:
                        envelope = self._parse_envelope(fields)
                        for handler in self._handlers:
                            await handler(envelope)
                        await self._client.xack(self._stream, self._group, msg_id)
                    except Exception:
                        log.exception(
                            "event_processing_error",
                            msg_id=msg_id,
                            stream=self._stream,
                        )

    def stop(self) -> None:
        self._running = False

    async def close(self) -> None:
        self.stop()
        await self._client.aclose()

    @staticmethod
    def _parse_envelope(fields: dict[bytes, bytes]) -> EventEnvelope:
        payload_raw = fields.get(b"payload", b"{}")
        return EventEnvelope(
            event_type=fields.get(b"event_type", b"").decode(),
            stream=fields.get(b"stream", b"").decode() if b"stream" in fields else "",
            payload=json.loads(payload_raw),
            correlation_id=fields.get(b"correlation_id", b"").decode(),
            source_agent=fields.get(b"source_agent", b"").decode(),
        )
