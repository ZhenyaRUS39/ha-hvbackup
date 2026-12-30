"""Commands exposed on the server and individual VM device pages."""

from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError

from .entity import Entity, register

ICONS = {
    "start": "mdi:backup-restore",
    "refresh": "mdi:refresh",
    "stop": "mdi:stop-circle-outline",
    "dequeue": "mdi:playlist-remove",
    "cancel": "mdi:calendar-remove",
    "save": "mdi:content-save-outline",
    "reset": "mdi:undo",
}


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Start, ["refresh"], list(ICONS))


class Start(Entity, ButtonEntity):
    @property
    def icon(self):
        return ICONS[self.key]

    def job(self):
        data = self.coordinator.data
        jobs = [data.get("active")] if self.key == "stop" else data.get("queue", [])
        return next(
            (
                job["jobId"]
                for job in jobs
                if isinstance(job, dict)
                and job.get("vm") == self.vm
                and job.get("jobId")
                and not job.get("stopping")
            ),
            None,
        )

    @property
    def available(self):
        h = self.coordinator
        if self.key == "cancel":
            return self.vm in h.plans
        if not super().available or not h.controls:
            return False
        if self.key == "refresh":
            return h.data.get("refreshEnabled") is True
        if self.key in ("stop", "dequeue"):
            return h.data.get("controlEnabled") is True and self.job() is not None
        if self.key == "save":
            return h.draft_state(self.vm) == "editing"
        if self.key == "reset":
            return self.vm in h.drafts
        return True

    async def async_press(self):
        h = self.coordinator
        if self.key == "refresh":
            await h.send(None, "refresh")
        elif self.key == "start":
            await h.start(self.vm)
        elif self.key == "cancel":
            await h.schedule(self.vm, 0)
        elif self.key == "save":
            await h.apply(self.vm)
        elif self.key == "reset":
            h.discard(self.vm)
        elif self.key in ("stop", "dequeue"):
            if not (job := self.job()):
                raise HomeAssistantError("No matching job")
            await h.send(self.vm, self.key, job_id=job)
