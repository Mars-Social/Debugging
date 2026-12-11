import pytest
import asyncio
from core.engine import Engine
from core.event_bus import EventBus

@pytest.mark.asyncio
async def test_event_bus_publishing():
    bus = EventBus()
    received_events = []

    async def sample_listener(data):
        received_events.append(data)

    bus.subscribe("test_topic", sample_listener)
    await bus.publish("test_topic", {"status": "active"})

    assert len(received_events) == 1
    assert received_events[0]["status"] == "active"
