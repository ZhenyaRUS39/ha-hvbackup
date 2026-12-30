"""Per-VM transfer speed and backup interval."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.exceptions import HomeAssistantError

from .editor import RuleField
from .entity import register


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Amount, [], ["speed", "minutes"])


class Amount(RuleField, NumberEntity):
    _attr_mode = NumberMode.BOX
    _attr_native_step = 1

    def __init__(self, hub, vm, key):
        super().__init__(hub, vm, key)
        speed = key == "speed"
        self._attr_native_min_value = 0 if speed else 1
        self._attr_native_max_value = 100000 if speed else 43200
        self._attr_native_unit_of_measurement = "MB/s" if speed else "min"
        self._attr_icon = "mdi:speedometer" if speed else "mdi:timer-outline"

    @property
    def available(self):
        if self.key == "speed":
            h = self.coordinator
            return (
                h.live
                and self.vm in h.rows
                and h.controls
                and h.data.get("controlEnabled") is True
            )
        return super().available

    @property
    def native_value(self):
        if self.key == "speed":
            return self.row.get("speedLimitMBps")
        return self.draft["minutes"]

    async def async_set_native_value(self, value):
        if not self.native_min_value <= value <= self.native_max_value or value != int(
            value
        ):
            raise HomeAssistantError("Choose a whole number within the allowed range")
        if self.key == "speed":
            await self.coordinator.send(self.vm, "speed", speed_limit_mbps=int(value))
        else:
            self.edit(int(value))
