"""Event publisher using Redis Streams XADD."""

from __future__ import annotations

import json

import redis.asyncio as aioredis

from ci_hub.config import RedisSettings
from ci_hub.event_bus.models import EventEnvelope
from ci_hub.utils.logging import get_correlation_id, get_logger

log = get_logger(__name__)


class EventPublisher:
    """Publishes events to Redis Streams via XADD."""

    def __init__(self, settings: RedisSettings) -> None:
        self._client = aioredis.from_url(settings.url)

    async def publish(self, stream: str, event: EventEnvelope) -> str:
        """Publish an event to a Redis stream. Returns the message ID."""
        if not event.correlation_id:
            event.correlation_id = get_correlation_id()

        data = {
            "event_type": event.event_type,
            "payload": json.dumps(event.payload, default=str),
            "correlation_id": event.correlation_id,
            "source_agent": event.source_agent,
            "timestamp": event.timestamp.isoformat(),
        }
        msg_id = await self._client.xadd(stream, data)
        log.info(
            "event_published",
            stream=stream,
            event_type=event.event_type,
            msg_id=msg_id,
        )
        return msg_id

    async def close(self) -> None:
        await self._client.aclose()
