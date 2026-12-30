"""Backup status and destination capacity."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .editor import describe_schedule
from .entity import Entity, register
from .protocol import capacity, last_copy, progress, timestamp


async def async_setup_entry(hass, entry, async_add_entities):
    register(
        entry,
        async_add_entities,
        Sensor,
        ["status"],
        [
            "last",
            "next",
            "copies",
            "progress",
            "disk",
            "nas",
            "result",
            "active_schedule",
            "schedule_state",
        ],
    )


class Sensor(Entity, SensorEntity):
    def __init__(self, hub, vm, key):
        super().__init__(hub, vm, key)
        if key == "active_schedule":
            self._attr_icon = "mdi:calendar-clock"
        if key == "schedule_state":
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = [
                "saved",
                "editing",
                "changed",
                "read_only",
                "choose_days",
                "duplicate_time",
            ]
            self._attr_icon = "mdi:calendar-check"
        if key in ("last", "next"):
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        if key in ("disk", "nas"):
            self._attr_device_class = SensorDeviceClass.DATA_SIZE
            self._attr_native_unit_of_measurement = "B"
            self._attr_suggested_unit_of_measurement = "GiB"
            self._attr_suggested_display_precision = 1
        if key == "progress":
            self._attr_native_unit_of_measurement = "%"

    @property
    def native_value(self):
        row = self.row
        data = self.coordinator.data
        if self.key == "status":
            return data.get("state")
        if self.key in ("last", "next"):
            value = (
                last_copy(row) if self.key == "last" else timestamp(row.get("nextUtc"))
            )
            return dt_util.utc_from_timestamp(value) if value else None
        if self.key == "progress":
            return progress(data, self.vm)
        if self.key == "copies":
            counts = [d.get("count") for d in row.get("destinations") or []]
            return (
                sum(counts) if counts and all(type(n) is int for n in counts) else None
            )
        if self.key == "active_schedule":
            return describe_schedule(row, self.coordinator.hass.config.language)
        if self.key == "schedule_state":
            return self.coordinator.draft_state(self.vm)
        if self.key == "result":
            return row.get("lastResult")
        return capacity(row, self.key)

    @property
    def extra_state_attributes(self):
        h = self.coordinator
        if self.key in ("schedule_state", "active_schedule"):
            return {
                "host_time_zone": h.data.get("timeZone"),
                "active": self.row.get("auto"),
                "saved_rule": self.row.get("rule"),
            }
        if self.key == "status":
            return {
                **h.data,
                "hvbackup_topic": h.topic,
                "plan": h.plan,
                "plans": list(h.plans.values()),
                "overdue_hours": h.entry.options.get("hours", 48),
                "controls": h.controls,
                "job_controls": h.controls and h.data.get("controlEnabled") is True,
            }
        return None

    async def async_refresh_vms(self):
        if self.key != "status":
            raise HomeAssistantError("Select the HvBackup server status sensor")
        await self.coordinator.send(None, "refresh")

    async def async_set_schedule(self, vm, mode, **options):
        if self.key != "status":
            raise HomeAssistantError("Select the HvBackup server status sensor")
        await self.coordinator.send(vm, "rule", rule={"mode": mode, **options})

    async def async_backup(
        self, vm, action="start", at=None, job_id=None, speed_limit_mbps=None
    ):
        if self.key != "status":
            raise HomeAssistantError("Select the HvBackup server status sensor")
        if action == "start":
            await self.coordinator.start(vm)
        elif action in ("stop", "dequeue", "speed"):
            await self.coordinator.send(
                vm, action, job_id=job_id, speed_limit_mbps=speed_limit_mbps
            )
        elif action == "cancel" or (action == "schedule" and at):
            await self.coordinator.schedule(vm, 0 if action == "cancel" else at)
        else:
            raise HomeAssistantError("Missing schedule time")
