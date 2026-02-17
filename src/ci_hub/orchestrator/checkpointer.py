"""Redis-backed LangGraph checkpointer for durable state."""

from __future__ import annotations

import json
from typing import Any

from ci_hub.config import RedisSettings
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)


class RedisCheckpointer:
    """Simple Redis-backed checkpointer for LangGraph state persistence.

    Stores serialized graph state keyed by thread_id + checkpoint_id.
    """

    def __init__(self, settings: RedisSettings) -> None:
        self._url = settings.url
        self._client = None
        self._prefix = "ci_hub:checkpoint:"

    async def _get_client(self):
        if self._client is None:
            import redis.asyncio as aioredis
            self._client = aioredis.from_url(self._url)
        return self._client

    async def save(self, thread_id: str, checkpoint_id: str, state: dict[str, Any]) -> None:
        client = await self._get_client()
        key = f"{self._prefix}{thread_id}:{checkpoint_id}"
        await client.set(key, json.dumps(state, default=str), ex=86400 * 7)

    async def load(self, thread_id: str, checkpoint_id: str) -> dict[str, Any] | None:
        client = await self._get_client()
        key = f"{self._prefix}{thread_id}:{checkpoint_id}"
        data = await client.get(key)
        if data is None:
            return None
        return json.loads(data)

    async def list_checkpoints(self, thread_id: str) -> list[str]:
        client = await self._get_client()
        pattern = f"{self._prefix}{thread_id}:*"
        keys = []
        async for key in client.scan_iter(match=pattern):
            checkpoint_id = key.decode().split(":")[-1]
            keys.append(checkpoint_id)
        return sorted(keys)
