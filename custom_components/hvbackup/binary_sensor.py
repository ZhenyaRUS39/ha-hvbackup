"""Backup health."""

import time

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)

from .entity import Entity, register
from .protocol import failed, overdue


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Health, ["online"], ["failed", "low", "late"])


class Health(Entity, BinarySensorEntity):
    @property
    def device_class(self):
        return (
            BinarySensorDeviceClass.CONNECTIVITY
            if self.key == "online"
            else BinarySensorDeviceClass.PROBLEM
        )

    @property
    def is_on(self):
        if self.key == "online":
            return self.coordinator.live
        if self.key == "failed":
            return failed(self.row)
        if self.key == "low":
            return self.row.get("lowSpace")
        return overdue(
            self.row, time.time(), self.coordinator.entry.options.get("hours", 48)
        )
