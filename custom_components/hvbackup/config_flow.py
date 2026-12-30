"""One config entry per base topic."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components import mqtt
from homeassistant.core import callback

from .protocol import DOMAIN, decode, topic_ok


def options(data):
    return {
        vol.Required("commands", default=data.get("commands", False)): bool,
        vol.Required("alerts", default=data.get("alerts", True)): bool,
        vol.Required("hours", default=data.get("hours", 48)): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=8760)
        ),
    }


class Flow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    topic = ""

    async def async_step_mqtt(self, discovery_info):
        obj = decode(discovery_info.payload)
        topic = obj.get("topic")
        if not topic_ok(topic) or not obj.get("host"):
            return self.async_abort(reason="bad_topic")
        await self.async_set_unique_id(topic)
        self._abort_if_unique_id_configured()
        self.topic = topic
        self.context["title_placeholders"] = {"topic": topic}
        return await self.async_step_user()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            topic = user_input["topic"].strip()
            if not topic_ok(topic):
                errors["topic"] = "bad_topic"
            elif not await mqtt.async_wait_for_mqtt_client(self.hass):
                errors["base"] = "mqtt"
            else:
                if self.unique_id != topic:
                    await self.async_set_unique_id(topic)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=topic,
                    data={"topic": topic},
                    options={k: v for k, v in user_input.items() if k != "topic"},
                )
        return self.async_show_form(
            step_id="user",
            errors=errors,
            data_schema=vol.Schema(
                {vol.Required("topic", default=self.topic): str, **options({})}
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return Options()


class Options(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(
            step_id="init", data_schema=vol.Schema(options(self.config_entry.options))
        )
