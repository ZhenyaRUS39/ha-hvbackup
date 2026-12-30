"""HvBackup MQTT integration."""

from pathlib import Path

import voluptuous as vol
from homeassistant.components import mqtt
from homeassistant.components.http import StaticPathConfig
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.service import async_register_platform_entity_service
from homeassistant.helpers.storage import Store

from .hub import Hub
from .protocol import DOMAIN

PLATFORMS = [
    "sensor",
    "binary_sensor",
    "button",
    "number",
    "select",
    "switch",
    "time",
    "datetime",
]


async def async_setup(hass, config):
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                "/hvbackup/hvbackup-card.js",
                str(Path(__file__).with_name("hvbackup-card.js")),
                False,
            ),
            StaticPathConfig(
                "/hvbackup/guide.pdf",
                str(Path(__file__).parent / "docs" / "02-HvBackup-Home-Assistant.pdf"),
                False,
            ),
        ]
    )
    async_register_platform_entity_service(
        hass,
        DOMAIN,
        "backup",
        entity_domain="sensor",
        func="async_backup",
        schema={
            vol.Required("vm"): str,
            vol.Optional("action", default="start"): vol.In(
                ["start", "schedule", "cancel", "stop", "dequeue", "speed"]
            ),
            vol.Optional("at"): vol.Coerce(int),
            vol.Optional("job_id"): str,
            vol.Optional("speed_limit_mbps"): vol.All(
                int, vol.Range(min=0, max=100000)
            ),
        },
    )
    async_register_platform_entity_service(
        hass,
        DOMAIN,
        "set_schedule",
        entity_domain="sensor",
        func="async_set_schedule",
        schema={
            vol.Required("vm"): str,
            vol.Required("mode"): vol.In(["off", "daily", "weekly", "interval"]),
            vol.Optional("time"): str,
            vol.Optional("second"): str,
            vol.Optional("days"): [vol.Any(int, str)],
            vol.Optional("minutes"): vol.All(int, vol.Range(min=1, max=43200)),
        },
    )
    async_register_platform_entity_service(
        hass,
        DOMAIN,
        "refresh_vms",
        entity_domain="sensor",
        func="async_refresh_vms",
        schema={},
    )
    return True


async def reload_entry(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_setup_entry(hass, entry):
    if not await mqtt.async_wait_for_mqtt_client(hass):
        raise ConfigEntryNotReady
    entry.runtime_data = hub = Hub(hass, entry)
    await hub.connect()
    entry.async_on_unload(entry.add_update_listener(reload_entry))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass, entry):
    await Store(hass, 1, DOMAIN + "." + entry.entry_id).async_remove()
