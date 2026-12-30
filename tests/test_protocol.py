import json
import sys
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "custom_components/hvbackup")
)
import protocol as p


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
