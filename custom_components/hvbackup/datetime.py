"""One-shot backups share their persistent plan with the dashboard."""

from homeassistant.components.datetime import DateTimeEntity
from homeassistant.util import dt as dt_util

from .entity import Entity, register


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, OneShot, [], ["once"])


class OneShot(Entity, DateTimeEntity):
    _attr_icon = "mdi:calendar-clock"

    @property
    def available(self):
        return super().available and self.coordinator.controls

    @property
    def native_value(self):
        plan = self.coordinator.plans.get(self.vm)
        return dt_util.utc_from_timestamp(plan["at"]) if plan else None

    async def async_set_value(self, value):
        await self.coordinator.schedule(self.vm, int(dt_util.as_utc(value).timestamp()))
