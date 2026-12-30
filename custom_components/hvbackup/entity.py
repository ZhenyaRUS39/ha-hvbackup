"""Server and VM devices."""

from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .protocol import DOMAIN


class Entity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, hub, vm, key):
        super().__init__(hub)
        self.vm = vm
        self.key = self._attr_translation_key = key
        if key in (
            "mode",
            "minutes",
            "time",
            "second",
            "twice",
            "save",
            "reset",
        ) or key.startswith("day_"):
            self._attr_entity_category = EntityCategory.CONFIG
        host = (DOMAIN, hub.entry.entry_id)
        uid = host[1] + (":" + vm if vm else "")
        self._attr_unique_id = uid + ":" + key
        info = DeviceInfo(
            identifiers={(DOMAIN, uid)}, name=vm or "HvBackup " + hub.topic
        )
        if vm:
            info["via_device"] = host
        self._attr_device_info = info

    @property
    def available(self):
        return self.key == "online" or (
            self.coordinator.live and (not self.vm or self.vm in self.coordinator.rows)
        )

    @property
    def row(self):
        return self.coordinator.rows.get(self.vm, {})


def register(entry, add, cls, host_keys, keys):
    hub = entry.runtime_data
    seen = set()
    if host_keys:
        add([cls(hub, None, key) for key in host_keys])

    @callback
    def update():
        new = hub.rows.keys() - seen
        if new:
            seen.update(new)
            add([cls(hub, vm, key) for vm in sorted(new) for key in keys])

    entry.async_on_unload(hub.async_add_listener(update))
    update()
