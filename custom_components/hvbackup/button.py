"""Immediate VM backup."""

from homeassistant.components.button import ButtonEntity

from .entity import Entity, register


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Start, ["refresh"], ["start"])


class Start(Entity, ButtonEntity):
    @property
    def available(self):
        return (
            super().available
            and self.coordinator.controls
            and (
                self.key != "refresh"
                or self.coordinator.data.get("refreshEnabled") is True
            )
        )

    async def async_press(self):
        if self.key == "refresh":
            await self.coordinator.send(None, "refresh")
        else:
            await self.coordinator.start(self.vm)
