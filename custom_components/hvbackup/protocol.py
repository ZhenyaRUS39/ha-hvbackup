"""HvBackup MQTT wire format. No Home Assistant imports."""

import json
import math
import re
from datetime import datetime

DOMAIN = "hvbackup"
STATES = {"running", "restoring", "loading", "error", "queued", "idle"}


def topic_ok(value):
    return (
        isinstance(value, str)
        and 0 < len(value.encode()) <= 256
        and value == value.strip()
        and not value.startswith("$")
        and not any(c in "+#" or ord(c) < 32 for c in value)
        and all(part.strip() for part in value.split("/"))
    )


def timestamp(text):
    if not isinstance(text, str):
        return None
    try:
        dt = datetime.fromisoformat(text)
        return dt.timestamp() if dt.tzinfo else None
    except (ValueError, OverflowError, OSError):
        return None


def decode(raw):
    if not raw or len(raw) > 1024 * 1024:
        return {}
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else {}
    except (ValueError, TypeError, RecursionError):
        return {}


def valid_status(obj):
    if not (
        isinstance(obj.get("host"), str)
        and obj["host"].strip()
        and isinstance(obj.get("state"), str)
        and obj["state"] in STATES
        and timestamp(obj.get("time"))
        and isinstance(obj.get("vms"), list)
        and isinstance(obj.get("queue", []), list)
        and isinstance(obj.get("mcp", []), list)
        and isinstance(obj.get("active") or {}, dict)
    ):
        return False
    seen = set()
    for row in obj["vms"]:
        if not isinstance(row, dict):
            return False
        name = row.get("vm")
        if (
            not isinstance(name, str)
            or not name.strip()
            or len(name) > 256
            or name in seen
        ):
            return False
        seen.add(name)
        if "rule" in row and not isinstance(row["rule"], dict):
            return False
        dest = row.get("destinations") or []
        if not isinstance(dest, list) or not all(isinstance(d, dict) for d in dest):
            return False
    return True


def last_copy(vm):
    return (
        max(
            (timestamp(d.get("lastUtc")) or 0 for d in vm.get("destinations") or []),
            default=0,
        )
        or None
    )


def failed(vm):
    return vm.get("lastResult") in ("error", "failed", "fail") or any(
        d.get("failed") for d in vm.get("destinations") or []
    )


def overdue(vm, now, hours):
    if not hours or not vm.get("auto") or (vm.get("rule") or {}).get("mode") == "off":
        return False
    last = last_copy(vm) or (
        timestamp(vm.get("lastStartUtc")) if vm.get("lastResult") == "ok" else None
    )
    if last:
        return now - last > hours * 3600
    upcoming = timestamp(vm.get("nextUtc"))
    return upcoming is not None and upcoming < now


def fresh(data, now):
    t = timestamp(data.get("time"))
    return t is not None and -30 <= now - t < 120


def schedule_rule(mode, *, time=None, second=None, days=None, minutes=None):
    rule = {"mode": mode}
    if mode == "interval" and type(minutes) is int and 1 <= minutes <= 43200:
        rule["minutes"] = minutes
    elif mode in ("daily", "weekly") and minutes is None:
        for field, value in (("time", time), ("second", second)):
            if field == "second" and value is None:
                continue
            if not isinstance(value, str) or not re.fullmatch(
                r"(?:[01]\d|2[0-3]):[0-5]\d(?::00)?", value, flags=re.ASCII
            ):
                raise ValueError("Use HH:MM in server time")
            rule[field] = value[:5]
        if rule["time"] == rule.get("second"):
            raise ValueError("Choose two different times")
        if mode == "weekly":
            if (
                not isinstance(days, list)
                or not 1 <= len(days) <= 7
                or not all(
                    type(d) in (str, int) and str(d) in list("1234560") for d in days
                )
            ):
                raise ValueError("Select weekdays from Monday (1) to Sunday (0)")
            values = [str(d) for d in days]
            if len(values) != len(set(values)):
                raise ValueError("Duplicate weekdays")
            rule["days"] = ",".join(values)
        elif days is not None:
            raise ValueError("Weekdays require weekly mode")
        return rule
    elif mode != "off" or minutes is not None:
        raise ValueError("Invalid backup mode or interval")
    if any(v is not None for v in (time, second, days)):
        raise ValueError("Unexpected schedule fields")
    return rule


def command(
    name, uid, action="start", *, job_id=None, speed_limit_mbps=None, rule=None
):
    if action == "refresh" and name is None:
        return json.dumps({"requestId": uid})
    if not isinstance(name, str) or not name.strip() or any(ord(c) < 32 for c in name):
        raise ValueError("Invalid VM name")
    data = {"vm": name, "requestId": uid}
    if action in ("stop", "dequeue"):
        if (
            not isinstance(job_id, str)
            or len(job_id) != 32
            or any(c not in "0123456789abcdefABCDEF" for c in job_id)
        ):
            raise ValueError("Invalid job ID")
        data["jobId"] = job_id
    elif action == "speed":
        if type(speed_limit_mbps) is not int or not 0 <= speed_limit_mbps <= 100000:
            raise ValueError("Invalid speed limit")
        data["speedLimitMBps"] = speed_limit_mbps
    elif action == "rule" and rule:
        data["rule"] = schedule_rule(**rule)
    elif action != "start":
        raise ValueError("Unsupported command")
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    if len(body.encode()) > 1024:
        raise ValueError("MQTT command too long")
    return body


def progress(data, name):
    job = data.get("active") or {}
    info = job.get("progress")
    if job.get("vm") == name and isinstance(info, dict):
        n = info.get("percent")
        if isinstance(n, (int, float)) and math.isfinite(n) and 0 <= n <= 100:
            return n
    return None


def capacity(row, kind):
    fallback = row.get("freeBytes") if kind == "disk" else None
    value = next(
        (
            item.get("freeBytes", fallback)
            for item in row.get("destinations") or []
            if item.get("kind") == kind
        ),
        fallback,
    )
    return value if type(value) is int and value >= 0 else None
