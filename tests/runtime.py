"""Smoke test in the official Home Assistant container."""

import asyncio
import json
import time
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant

from custom_components.hvbackup import binary_sensor, button, config_flow, hub, sensor


async def run():
    hass = HomeAssistant("/tmp")
    entry = SimpleNamespace(
        entry_id="demo",
        data={"topic": "lab/HV"},
        options={},
        async_on_unload=lambda cb: None,
    )
    h = hub.Hub(hass, entry)
    h.connected = True
    row = {
        "vm": "VM",
        "freeBytes": 999,
        "destinations": [{"kind": "nas", "freeBytes": 123}],
    }
    h.receive(
        SimpleNamespace(
            topic="lab/HV/status",
            payload=json.dumps(
                {
                    "host": "HV",
                    "state": "idle",
                    "time": datetime.now(UTC).isoformat(),
                    "vms": [row],
                }
            ),
        )
    )
    assert sensor.Sensor(h, "VM", "nas").native_value == 123
    assert binary_sensor.Health(h, None, "online").is_on
    start = button.Start(h, "VM", "start")
    assert not start.available
    entry.options["commands"] = True
    assert start.available

    async def publish(hass, topic, payload, qos, retain):
        assert not retain and topic == "lab/HV/command/start"
        h.receive(
            SimpleNamespace(
                topic="lab/HV/ack",
                payload=json.dumps({**json.loads(payload), "accepted": True}),
                retain=False,
            )
        )

    h.store = AsyncMock()
    with patch.object(hub.mqtt, "async_publish", side_effect=publish) as pub:
        await start.async_press()
        await h.schedule("VM", int(time.time()) + 60)
        h.plan["at"] -= 61
        await h.tick(None)
        await h.tick(None)
        assert not h.plan and pub.await_count == 2
    assert config_flow.Flow.VERSION == 1
    print("PASS runtime")


asyncio.run(run())
