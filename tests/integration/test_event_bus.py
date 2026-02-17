"""Integration test for event bus — requires Redis running."""

from __future__ import annotations

import pytest

from ci_hub.config import RedisSettings
from ci_hub.event_bus.models import EventEnvelope, StreamName
from ci_hub.event_bus.publisher import EventPublisher

pytestmark = pytest.mark.skipif(
    True,  # Set to False when Redis is running
    reason="Requires Redis container",
)


@pytest.fixture
async def publisher():
    settings = RedisSettings()
    pub = EventPublisher(settings)
    yield pub
    await pub.close()


class TestEventBus:
    async def test_publish(self, publisher):
        event = EventEnvelope(
            event_type="test_event",
            stream=StreamName.AGENT_EVENTS,
            payload={"test": True},
            source_agent="test",
        )
        msg_id = await publisher.publish(StreamName.AGENT_EVENTS, event)
        assert msg_id is not None
