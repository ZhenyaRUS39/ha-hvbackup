"""Recurring run times in the Hyper-V host's wall-clock time."""

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.exceptions import HomeAssistantError

from .editor import RuleField
from .entity import register


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, RunTime, [], ["time", "second"])


class RunTime(RuleField, TimeEntity):
    _attr_icon = "mdi:clock-outline"

    @property
    def native_value(self):
        try:
            return time.fromisoformat(self.draft[self.key])
        except (TypeError, ValueError):
            return None

    async def async_set_value(self, value):
        if value.second or value.microsecond:
            raise HomeAssistantError("Use hours and minutes without seconds")
        self.edit(value.strftime("%H:%M"))
