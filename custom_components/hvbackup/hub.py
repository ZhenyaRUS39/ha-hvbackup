"""One subscription group and persistent one-shot timers per VM."""

import asyncio
import logging
import time
import uuid
from datetime import timedelta

from homeassistant.components import mqtt, persistent_notification
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .editor import fields, options, relevant
from .protocol import (
    DOMAIN,
    command,
    decode,
    failed,
    fresh,
    overdue,
    valid_status,
)


class Hub(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        self.entry = entry
        self.topic = entry.data["topic"]
        super().__init__(
            hass, logging.getLogger(__name__), name=self.topic, config_entry=entry
        )
        self.data = {}
        self.rows = {}
        self.connected = False
        self.started = time.time()
        self.warnings = set()
        self.waiters = {}
        self.plans = {}
        self.drafts = {}
        self.refreshing = {}
        self.store = Store(hass, 1, DOMAIN + "." + entry.entry_id)
        self.lock = asyncio.Lock()
        self.inflight = set()

    @property
    def plan(self):
        # Keep the next plan available for cards from versions before 1.2.
        return min(self.plans.values(), key=lambda plan: plan["at"], default=None)

    @property
    def live(self):
        return self.connected and fresh(self.data, time.time())

    @property
    def controls(self):
        return (
            self.entry.options.get("commands", False)
            and self.data.get("commandsEnabled", True) is True
        )

    async def connect(self):
        saved = await self.store.async_load() or {}
        self.plans = {saved["vm"]: saved} if "vm" in saved else saved.get("plans", {})
        for suffix in ["status", "availability", "ack", "events"]:
            unsub = await mqtt.async_subscribe(
                self.hass, self.topic + "/" + suffix, self.receive, qos=1
            )
            self.entry.async_on_unload(unsub)
        self.entry.async_on_unload(
            async_track_time_interval(self.hass, self.tick, timedelta(seconds=10))
        )
        self.entry.async_on_unload(self.close)

    @callback
    def close(self):
        for waiter in (*self.waiters.values(), *self.refreshing.values()):
            if not waiter.done():
                waiter.cancel()
        for key in self.warnings:
            persistent_notification.async_dismiss(self.hass, key)

    @callback
    def receive(self, msg):
        suffix = msg.topic.rsplit("/", 1)[1]
        if suffix == "availability":
            self.connected = msg.payload == "online"
        else:
            obj = decode(msg.payload)
            if suffix == "ack":
                uid = obj.get("requestId")
                if (
                    isinstance(uid, str)
                    and (future := self.waiters.get(uid))
                    and not future.done()
                    and not msg.retain
                ):
                    future.set_result(obj)
                return
            if suffix == "events":
                if (
                    not msg.retain
                    and obj.get("event") == "failed"
                    and self.entry.options.get("alerts", True)
                ):
                    self.notify("failure", "Backup failed: " + str(obj.get("vm", "?")))
                return
            if not valid_status(obj):
                return
            self.rows = {v["vm"]: v for v in obj["vms"]}
            for vm in self.drafts.keys() - self.rows.keys():
                if obj["state"] not in ("loading", "error"):
                    self.drafts.pop(vm)
            self.data = obj
            rid = obj.get("refreshId")
            if (
                isinstance(rid, str)
                and not getattr(msg, "retain", False)
                and (done := self.refreshing.get(rid))
                and not done.done()
            ):
                done.set_result(
                    not obj.get("refreshFailed") and obj["state"] != "error"
                )
        self.changed()

    @callback
    def notify(self, key, message):
        persistent_notification.async_create(
            self.hass,
            message,
            title="HvBackup · " + self.topic,
            notification_id=DOMAIN + "_" + self.entry.entry_id + "_" + key,
        )

    @callback
    def changed(self):
        now = time.time()
        if self.entry.options.get("alerts", True):
            alerts = {}
            if not self.live:
                if now - self.started > 120:
                    alerts["offline"] = "No fresh status from " + self.topic
            else:
                for key, label, test in [
                    ("space", "Low disk space", lambda row: row.get("lowSpace")),
                    ("failed", "Backup or storage error", failed),
                    (
                        "late",
                        "Backup overdue",
                        lambda row: overdue(
                            row, now, self.entry.options.get("hours", 48)
                        ),
                    ),
                ]:
                    names = [n for n, row in self.rows.items() if test(row)]
                    if names:
                        alerts[key] = label + ": " + ", ".join(names)
            latest = set()
            for key, text in alerts.items():
                full = DOMAIN + "_" + self.entry.entry_id + "_" + key
                latest.add(full)
                if full not in self.warnings:
                    self.notify(key, text)
            for old in self.warnings - latest:
                persistent_notification.async_dismiss(self.hass, old)
            self.warnings = latest
        self.async_set_updated_data(self.data)

    def check(self, name):
        if (
            not self.controls
            or not self.live
            or name not in self.rows
            or self.data.get("state") not in ("idle", "running", "queued")
        ):
            raise HomeAssistantError("Check host, VM and MQTT command permissions")
        if name in self.inflight:
            raise HomeAssistantError("Command awaiting confirmation")

    def draft(self, name):
        if name in self.drafts:
            return self.drafts[name][1]
        return fields(self.rows.get(name, {}))

    def draft_state(self, name):
        if not self.controls or self.data.get("rulesEnabled") is not True:
            return "read_only"
        if name not in self.drafts:
            return "saved"
        original, draft = self.drafts[name]
        if original != fields(self.rows.get(name, {})):
            return "changed"
        rule = options(draft)
        if rule.get("days") == []:
            return "choose_days"
        if "second" in rule and rule["time"] == rule["second"]:
            return "duplicate_time"
        return "editing"

    @callback
    def edit(self, name, key, value):
        self.check(name)
        if self.data.get("rulesEnabled") is not True or not self.rows[name].get("rule"):
            raise HomeAssistantError("Enable MQTT schedule changes in HvBackup")
        if not relevant(key, self.draft(name)):
            raise HomeAssistantError("This field is inactive for the selected schedule")
        original = fields(self.rows[name])
        baseline, draft = self.drafts.setdefault(name, (original, original.copy()))
        draft[key] = value
        if options(draft) == options(baseline):
            self.drafts.pop(name)
        self.changed()

    @callback
    def discard(self, name):
        if name in self.inflight:
            raise HomeAssistantError("Command awaiting confirmation")
        self.drafts.pop(name, None)
        self.changed()

    async def apply(self, name):
        self.check(name)
        if self.draft_state(name) != "editing":
            raise HomeAssistantError("Reload the current schedule before editing")
        draft = self.draft(name)
        rule = options(draft)
        await self.send(name, "rule", rule=rule)
        self.discard(name)

    async def start(self, name, uid=None):
        await self.send(name, "start", uid=uid)

    async def send(
        self, name, action, *, uid=None, job_id=None, speed_limit_mbps=None, rule=None
    ):
        if action == "refresh":
            if (
                name is not None
                or not self.controls
                or not self.live
                or self.data.get("refreshEnabled") is not True
                or self.refreshing
            ):
                raise HomeAssistantError(
                    "Check HvBackup 1.27, MQTT permissions and active refresh"
                )
        else:
            self.check(name)
        if action == "rule" and self.data.get("rulesEnabled") is not True:
            raise HomeAssistantError(
                "Enable MQTT schedule changes in HvBackup 1.27 or later"
            )
        if (
            action in ("stop", "dequeue", "speed")
            and self.data.get("controlEnabled") is not True
        ):
            raise HomeAssistantError("Enable job controls in HvBackup 1.26 or later")
        active = self.data.get("active") or {}
        queue = self.data.get("queue", [])
        if action in ("stop", "dequeue"):
            jobs = [active] if action == "stop" else queue
            if not any(
                isinstance(job, dict)
                and job.get("vm") == name
                and job.get("jobId") == job_id
                and not job.get("stopping")
                for job in jobs
            ):
                raise HomeAssistantError("Job changed. Refresh status")
        uid = uid or uuid.uuid4().hex
        try:
            body = command(
                name,
                uid,
                action,
                job_id=job_id,
                speed_limit_mbps=speed_limit_mbps,
                rule=rule,
            )
        except ValueError as exc:
            raise HomeAssistantError(str(exc)) from exc
        self.inflight.add(name)
        future = self.waiters[uid] = self.hass.loop.create_future()
        if action == "refresh":
            finished = self.refreshing[uid] = self.hass.loop.create_future()
        try:
            async with asyncio.timeout(20):
                await mqtt.async_publish(
                    self.hass,
                    self.topic + "/command/" + action,
                    body,
                    qos=1,
                    retain=False,
                )
                reply = await future
            if reply.get("accepted") is not True or reply.get("vm") != name:
                raise HomeAssistantError(
                    "HvBackup: " + str(reply.get("reason", "invalid acknowledgement"))
                )
            if action in ("refresh", "rule") and reply.get("action") != action:
                raise HomeAssistantError("Unexpected action in acknowledgement")
            if action == "refresh":
                async with asyncio.timeout(90):
                    if not await finished:
                        raise HomeAssistantError(
                            "Hyper-V did not return the virtual machine list"
                        )
            if action == "rule" and reply.get("rule") != decode(body)["rule"]:
                raise HomeAssistantError("Unexpected schedule in acknowledgement")
            if action in ("stop", "dequeue") and reply.get("jobId") != job_id:
                raise HomeAssistantError("Unexpected job ID in acknowledgement")
            if action == "speed" and reply.get("speedLimitMBps") != speed_limit_mbps:
                raise HomeAssistantError("Unexpected speed limit in acknowledgement")
        except TimeoutError as exc:
            raise HomeAssistantError(
                "No confirmation from HvBackup. Check status before retrying"
            ) from exc
        finally:
            self.inflight.discard(name)
            self.waiters.pop(uid, None)
            self.refreshing.pop(uid, None)

    async def save_plans(self, plans):
        if plans:
            await self.store.async_save({"plans": plans})
        else:
            await self.store.async_remove()
        self.plans = plans
        self.changed()

    async def schedule(self, name, at):
        async with self.lock:
            plans = self.plans.copy()
            if at:
                self.check(name)
                if not time.time() < at < time.time() + 366 * 86400:
                    raise HomeAssistantError("Choose a future date within a year")
                plans[name] = {"vm": name, "at": at, "id": uuid.uuid4().hex}
            elif name in plans:
                del plans[name]
            else:
                return
            await self.save_plans(plans)

    async def tick(self, now):
        self.changed()
        async with self.lock:
            moment = time.time()
            due = [p for p in self.plans.values() if p["at"] <= moment]
            if not due:
                return
            await self.save_plans(
                {n: p for n, p in self.plans.items() if p["at"] > moment}
            )
        await asyncio.gather(*(self.run_plan(p) for p in due))

    async def run_plan(self, plan):
        name = plan["vm"]
        if time.time() - plan["at"] >= 90:
            self.notify("missed_" + name, "Missed one-shot backup: " + name)
            return
        try:
            await self.start(name, plan["id"])
        except (HomeAssistantError, ValueError) as exc:
            self.notify("missed_" + name, name + " · " + str(exc))
