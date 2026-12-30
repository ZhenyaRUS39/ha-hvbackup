"""One subscription group and one persisted one-shot timer per server."""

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
        self.plan = None
        self.store = Store(hass, 1, DOMAIN + "." + entry.entry_id)
        self.lock = asyncio.Lock()
        self.inflight = set()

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
        self.plan = await self.store.async_load()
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
        for waiter in self.waiters.values():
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
            self.data = obj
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

    async def start(self, name, uid=None):
        await self.send(name, "start", uid=uid)

    async def send(self, name, action, *, uid=None, job_id=None, speed_limit_mbps=None):
        self.check(name)
        if action != "start" and self.data.get("controlEnabled") is not True:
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
                name, uid, action, job_id=job_id, speed_limit_mbps=speed_limit_mbps
            )
        except ValueError as exc:
            raise HomeAssistantError(str(exc)) from exc
        self.inflight.add(name)
        future = self.waiters[uid] = self.hass.loop.create_future()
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
            if action in ("stop", "dequeue") and reply.get("jobId") != job_id:
                raise HomeAssistantError("Unexpected job ID in acknowledgement")
            if action == "speed" and reply.get("speedLimitMBps") != speed_limit_mbps:
                raise HomeAssistantError("Unexpected speed limit in acknowledgement")
        except TimeoutError as exc:
            raise HomeAssistantError(
                "No acknowledgement. Check queue before retrying"
            ) from exc
        finally:
            self.inflight.discard(name)
            self.waiters.pop(uid, None)

    async def schedule(self, name, at):
        async with self.lock:
            if at:
                self.check(name)
                if self.plan or not time.time() < at < time.time() + 366 * 86400:
                    raise HomeAssistantError(
                        "Cancel existing plan or choose a future date"
                    )
                plan = {"vm": name, "at": at, "id": uuid.uuid4().hex}
                await self.store.async_save(plan)
                self.plan = plan
            elif self.plan and self.plan["vm"] == name:
                await self.store.async_remove()
                self.plan = None
            self.changed()

    async def tick(self, now):
        self.changed()
        async with self.lock:
            plan = self.plan
            if not plan or plan["at"] > time.time():
                return
            await self.store.async_remove()
            self.plan = None
            self.changed()
        if time.time() - plan["at"] >= 90:
            self.notify("missed", "Missed one-shot backup: " + plan["vm"])
            return
        try:
            await self.start(plan["vm"], plan["id"])
        except (HomeAssistantError, ValueError) as exc:
            self.notify("missed", plan["vm"] + " · " + str(exc))
