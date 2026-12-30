import importlib.util
import json
import unittest
from pathlib import Path

# Load just the wire format. A sys.path entry here would shadow stdlib datetime and select.
spec = importlib.util.spec_from_file_location(
    "hvbackup_protocol",
    Path(__file__).resolve().parents[1] / "custom_components/hvbackup/protocol.py",
)
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class Protocol(unittest.TestCase):
    def test_capacity(self):
        row = {
            "freeBytes": 500,
            "destinations": [
                {"kind": "disk", "freeBytes": 400},
                {"kind": "nas", "freeBytes": 0},
            ],
        }
        self.assertEqual(p.capacity(row, "nas"), 0)
        self.assertEqual(p.capacity(row, "disk"), 400)
        del row["destinations"][1]["freeBytes"]
        self.assertIsNone(p.capacity(row, "nas"))
        self.assertIsNone(p.capacity({"freeBytes": 500}, "nas"))
        self.assertEqual(p.capacity({"freeBytes": 500}, "disk"), 500)

    def test_status(self):
        row = {
            "vm": "VM",
            "auto": True,
            "destinations": [{"lastUtc": "2026-01-01T00:00:00Z"}],
        }
        payload = {
            "host": "HV",
            "time": "2026-01-01T12:00:00Z",
            "state": "idle",
            "vms": [row],
        }
        self.assertTrue(p.valid_status(payload))
        now = p.timestamp(payload["time"])
        self.assertTrue(p.fresh(payload, now))
        self.assertFalse(p.fresh(payload, now + 120))
        self.assertTrue(p.overdue(row, now, 6))
        self.assertFalse(p.overdue(row, now, 48))
        payload["vms"].append(row)
        self.assertFalse(p.valid_status(payload))

    def test_commands(self):
        self.assertTrue(p.topic_ok("lab/HV-01"))
        for topic in ["", "a/+", "#", "a//b", "$SYS"]:
            self.assertFalse(p.topic_ok(topic))
        self.assertEqual(
            json.loads(p.command('VM "1"', "test")),
            {"vm": 'VM "1"', "requestId": "test"},
        )
        self.assertRaises(ValueError, p.command, "\n", "test")
        self.assertEqual(p.decode("{"), {})

    def test_schedule(self):
        self.assertEqual(
            json.loads(p.command(None, "abc", "refresh")), {"requestId": "abc"}
        )
        weekly = {
            "mode": "weekly",
            "time": "00:00:00",
            "days": [1, "3", 0],
            "second": "23:59",
        }
        data = json.loads(p.command("ВМ", "abc", "rule", rule=weekly))
        self.assertEqual(
            data,
            {
                "vm": "ВМ",
                "requestId": "abc",
                "rule": {
                    "mode": "weekly",
                    "time": "00:00",
                    "days": "1,3,0",
                    "second": "23:59",
                },
            },
        )
        for rule in (
            {"mode": "daily", "time": "08:00"},
            {"mode": "interval", "minutes": 43200},
            {"mode": "off"},
        ):
            self.assertEqual(rule, p.schedule_rule(**rule))
        for rule in (
            {"mode": "weekly", "time": "23:00", "days": []},
            {**weekly, "days": [0, "0"]},
            {**weekly, "days": [7]},
            {**weekly, "time": "23:59"},
            {**weekly, "second": "24:00"},
            {"mode": "daily", "time": "09:00:01"},
            {"mode": "daily", "time": "09:00", "days": [1]},
            {"mode": "off", "time": "09:00"},
            {"mode": "interval", "minutes": True},
            {"mode": "interval", "minutes": 0},
            {"mode": "interval", "minutes": 43201},
        ):
            self.assertRaises(ValueError, p.schedule_rule, **rule)
        self.assertFalse(
            p.overdue(
                {
                    "auto": True,
                    "rule": {"mode": "off"},
                    "nextUtc": "2001-01-01T00:00:00Z",
                },
                2000000000,
                48,
            )
        )

    def test_job_control(self):
        job = "a" * 32
        for action in ["stop", "dequeue"]:
            data = json.loads(p.command("vm", "req", action, job_id=job))
            self.assertEqual(data, {"vm": "vm", "requestId": "req", "jobId": job})
            for invalid in [None, "wrong", "z" * 32]:
                self.assertRaises(
                    ValueError, p.command, "vm", "req", action, job_id=invalid
                )
        for n in (0, 50, 100000):
            body = p.command("vm", "req", "speed", speed_limit_mbps=n)
            self.assertEqual(json.loads(body)["speedLimitMBps"], n)
        for n in (-1, True, "7", None, 1.1, 100001):
            self.assertRaises(
                ValueError, p.command, "vm", "req", "speed", speed_limit_mbps=n
            )
        self.assertRaises(ValueError, p.command, "vm", "req", "delete")
