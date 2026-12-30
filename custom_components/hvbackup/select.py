"""Schedule frequency selector."""

from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import HomeAssistantError

from .editor import MODES, RuleField
from .entity import register


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Frequency, [], ["mode"])


class Frequency(RuleField, SelectEntity):
    _attr_options = MODES
    _attr_icon = "mdi:calendar-sync"

    @property
    def current_option(self):
        return self.draft["mode"]

    async def async_select_option(self, option):
        if option not in MODES:
            raise HomeAssistantError("Unknown frequency")
        self.edit(option)
