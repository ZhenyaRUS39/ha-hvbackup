"""Immediate VM backup."""

from homeassistant.components.button import ButtonEntity

from .entity import Entity, register


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Start, [], ["start"])


class Start(Entity, ButtonEntity):
    @property
    def available(self):
        return super().available and self.coordinator.controls

    async def async_press(self):
        await self.coordinator.start(self.vm)
