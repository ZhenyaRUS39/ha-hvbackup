"""Smoke test in the official Home Assistant container."""

import asyncio
import json
import time
from datetime import UTC, datetime
from datetime import time as clock
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components.hvbackup import (
    binary_sensor,
    button,
    config_flow,
    hub,
    number,
    select,
    sensor,
    switch,
)
from custom_components.hvbackup import datetime as date_entities
from custom_components.hvbackup import time as time_entities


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
    # Native device page and Lovelace control the same VM through a single hub.
    row = h.rows["VM"]
    row.update(auto=True, rule={"mode": "daily", "time": "01:55"}, speedLimitMBps=30)
    mode = select.Frequency(h, "VM", "mode")
    monday = switch.Toggle(h, "VM", "day_1")
    saturday = switch.Toggle(h, "VM", "day_6")
    twice = switch.Toggle(h, "VM", "twice")
    first = time_entities.RunTime(h, "VM", "time")
    second = time_entities.RunTime(h, "VM", "second")
    save = button.Start(h, "VM", "save")
    reset = button.Start(h, "VM", "reset")
    state = sensor.Sensor(h, "VM", "schedule_state")
    active = sensor.Sensor(h, "VM", "active_schedule")
    from custom_components.hvbackup.editor import describe_schedule

    assert describe_schedule(row, "ru") == "Ежедневно · 01:55"
    assert (
        describe_schedule(
            {"auto": True, "rule": {"mode": "weekly", "days": "5", "time": "03:00"}},
            "ru",
        )
        == "По дням недели · Пт в 03:00"
    )
    assert (
        describe_schedule(
            {
                "auto": True,
                "rule": {
                    "mode": "weekly",
                    "days": "0,1",
                    "time": "03:00",
                    "second": "14:00",
                },
            },
            "en",
        )
        == "Weekly · Mon, Sun at 03:00 and 14:00"
    )
    assert (
        describe_schedule(
            {"auto": True, "rule": {"mode": "interval", "minutes": 60}}, "ru"
        )
        == "Интервал · 60 мин"
    )
    assert (
        describe_schedule(
            {"auto": False, "rule": {"mode": "interval", "minutes": 60}}, "ru"
        )
        == "Автокопирование выключено"
    )
    assert describe_schedule({"auto": True}, "ru") is None
    amount = number.Amount(h, "VM", "minutes")
    assert all(
        x.entity_category == EntityCategory.CONFIG
        for x in (mode, save, reset, monday, amount, first, twice, second)
    )
    assert start.entity_category is None and active.entity_category is None
    assert not amount.available and not monday.available and not second.available
    try:
        await amount.async_set_native_value(15)
    except HomeAssistantError:
        pass
    else:
        raise AssertionError("Inactive interval accepted")
    assert not h.drafts
    saved_text = active.native_value
    assert "01:55" in saved_text
    assert (
        mode.available
        and mode.current_option == "daily"
        and state.native_value == "saved"
    )
    assert (
        not save.available
        and not reset.available
        and first.native_value == clock(1, 55)
    )
    with patch.object(hub.mqtt, "async_publish", side_effect=rule_or_refresh) as pub:
        await twice.async_turn_on()
        await second.async_set_value(clock(11, 11))
        await twice.async_turn_off()
        assert not second.available and not save.available and not h.drafts
        await mode.async_select_option("off")
        assert not (
            amount.available
            or first.available
            or twice.available
            or second.available
            or monday.available
        )
        await reset.async_press()
        await mode.async_select_option("weekly")
        assert not save.available and state.native_value == "choose_days"
        await monday.async_turn_on()
        await saturday.async_turn_on()
        await twice.async_turn_on()
        assert second.available and monday.available and not amount.available
        await second.async_set_value(clock(1, 55))
        assert not save.available and state.native_value == "duplicate_time"
        await second.async_set_value(clock(16, 42))
        await first.async_set_value(clock(2, 0))
        assert second.native_value == clock(16, 42) and twice.is_on
        await twice.async_turn_off()
        assert not second.available
        try:
            await second.async_set_value(clock(10, 20))
        except HomeAssistantError:
            pass
        else:
            raise AssertionError("Inactive second time accepted")
        assert save.available and reset.available and "Extra" not in h.drafts
        assert state.native_value == "editing" and active.native_value == saved_text
        pub.assert_not_awaited()
        await save.async_press()
        assert pub.await_count == 1 and not h.drafts
        await mode.async_select_option("interval")
        assert (
            amount.available
            and not first.available
            and not twice.available
            and not monday.available
        )
        await amount.async_set_native_value(90)
        assert amount.native_value == 90 and active.native_value == saved_text
        assert pub.await_count == 1
        row["rule"]["time"] = "05:55"
        assert state.native_value == "changed" and not save.available
        await reset.async_press()
        assert first.native_value == clock(5, 55) and not reset.available
    once = date_entities.OneShot(h, "VM", "once")
    at = int(time.time()) + 3600
    await once.async_set_value(datetime.fromtimestamp(at, UTC))
    assert once.native_value.timestamp() == at
    cancel = button.Start(h, "VM", "cancel")
    assert cancel.available
    await cancel.async_press()
    assert not cancel.available and once.native_value is None
    with patch.object(hub.mqtt, "async_publish", side_effect=control) as pub:
        speed = number.Amount(h, "VM", "speed")
        assert speed.native_value == 30 and speed.available
        action = "speed"
        await speed.async_set_native_value(0)
        for action in ("stop", "dequeue"):
            button_entity = button.Start(h, "VM", action)
            assert button_entity.available
            assert not button.Start(h, "Extra", action).available
            await button_entity.async_press()
        assert pub.await_count == 3
    assert config_flow.Flow.VERSION == 1
    print("PASS runtime")


asyncio.run(run())
