"""Weekday selection and second backup switch."""

from homeassistant.components.switch import SwitchEntity

from .editor import DAYS, RuleField
from .entity import register


async def async_setup_entry(hass, entry, async_add_entities):
    register(
        entry, async_add_entities, Toggle, [], ["twice", *(f"day_{d}" for d in DAYS)]
    )


class Toggle(RuleField, SwitchEntity):
    @property
    def icon(self):
        return "mdi:clock-plus-outline" if self.key == "twice" else "mdi:calendar-week"

    @property
    def is_on(self):
        return self.draft[self.key]

    async def async_turn_on(self, **kwargs):
        self.edit(True)

    async def async_turn_off(self, **kwargs):
        self.edit(False)
