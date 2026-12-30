"""Smoke test in the official Home Assistant container."""

import asyncio
import json
import time
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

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
    status = sensor.Sensor(h, None, "status")
    job = "a" * 32
    h.data["active"] = {"vm": "VM", "jobId": job}
    h.data["queue"] = [{"vm": "VM", "jobId": "b" * 32}]
    assert not status.extra_state_attributes["job_controls"]

    async def control(hass, topic, payload, qos, retain):
        cmd = json.loads(payload)
        assert cmd["vm"] == "VM" and qos == 1 and not retain
        assert topic == "lab/HV/command/" + action
        h.receive(
            SimpleNamespace(
                topic="lab/HV/ack",
                payload=json.dumps({**cmd, "accepted": True}),
                retain=False,
            )
        )

    with patch.object(hub.mqtt, "async_publish", side_effect=control) as pub:
        for enabled, target in [(False, job), (True, "c" * 32)]:
            h.data["controlEnabled"] = enabled
            try:
                await status.async_backup("VM", "stop", job_id=target)
            except HomeAssistantError:
                pass
            else:
                raise AssertionError("stale or disallowed stop")
        pub.assert_not_awaited()
        assert status.extra_state_attributes["job_controls"]
        for action, args in [
            ("stop", {"job_id": job}),
            ("dequeue", {"job_id": "b" * 32}),
            ("speed", {"speed_limit_mbps": 0}),
            ("speed", {"speed_limit_mbps": 70}),
        ]:
            await status.async_backup("VM", action, **args)
        assert pub.await_count == 4 and not h.inflight

    async def rule_or_refresh(hass, topic, payload, qos, retain):
        assert not retain and qos == 1
        cmd = json.loads(payload)
        action = topic.rsplit("/", 1)[1]
        if action == "refresh":
            assert set(cmd) == {"requestId"}
            # A fresh status may race ahead of the acknowledgement.
            h.receive(
                SimpleNamespace(
                    topic="lab/HV/status",
                    retain=False,
                    payload=json.dumps(
                        {
                            **h.data,
                            "vms": [row, {"vm": "Extra"}],
                            "refreshId": cmd["requestId"],
                        }
                    ),
                )
            )
        else:
            assert action == "rule" and cmd["vm"] == "VM"
            assert cmd["rule"] == {"mode": "weekly", "time": "02:00", "days": "1,6"}
        h.receive(
            SimpleNamespace(
                topic="lab/HV/ack",
                retain=False,
                payload=json.dumps({**cmd, "action": action, "accepted": True}),
            )
        )

    with patch.object(hub.mqtt, "async_publish", side_effect=rule_or_refresh) as pub:
        try:
            await status.async_set_schedule("VM", "off")
        except HomeAssistantError:
            pass
        else:
            raise AssertionError("must require explicit rule permission")
        pub.assert_not_awaited()
        h.data.update(refreshEnabled=True, rulesEnabled=True)
        await button.Start(h, None, "refresh").async_press()
        assert "Extra" in h.rows and not h.refreshing
        await status.async_set_schedule("VM", "weekly", time="02:00", days=[1, 6])
        assert pub.await_count == 2
        at = int(time.time()) + 1800
        await h.schedule("VM", at)
        await h.schedule("Extra", at)
        await h.schedule("VM", at + 100)
        assert len(h.plans) == 2 and h.plan["vm"] == "Extra"
        await h.schedule("Extra", 0)
        assert list(h.plans) == ["VM"] and h.plan["at"] == at + 100
    assert config_flow.Flow.VERSION == 1
    print("PASS runtime")


asyncio.run(run())
