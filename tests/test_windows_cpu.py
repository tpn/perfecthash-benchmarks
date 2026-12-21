# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Exercise Windows raw timing checks on any host."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from windows_cpu import windows_affinity, windows_summary  # noqa: E402


class WindowsCpuTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.raw = Path(directory.name)
        self.point = [1, 2, 3200, 3200]
        self.row = {"status": "ok", "windows_qos": "high",
                    "samples_ns": [21, 23], "windows_samples": [self.point * 2, self.point * 2]}

    def write(self, name="extra.jsonl"):
        (self.raw / name).write_text(json.dumps(self.row) + '\n{"status":"unsupported"}\n')

    def test_affinity(self):
        self.assertEqual(windows_affinity(None), "default")
        self.assertEqual(windows_affinity("5"), "0:5")
        self.assertEqual(windows_affinity("1:63"), "1:63")
        for invalid in ("", "64", "1:64", "-1", "1:2:3", "65535:0", "2,5", "0:"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                windows_affinity(invalid)

    def test_stable(self):
        for name in ("aot.jsonl", "online.jsonl", "extra.jsonl"):
            self.write(name)
        result = windows_summary(self.raw, "1:2", "high", 3200)
        self.assertEqual(result["samples"], 6)
        self.assertEqual(result["observed_cpus"], ["1:2"])
        self.assertEqual(result["below_max_readings"], 0)

    def test_migration_and_drift(self):
        self.row["windows_samples"][1] = self.point + [0, 2, 1500, 3200]
        self.write()
        result = windows_summary(self.raw, "default", "high", None)
        self.assertEqual(result["observed_cpus"], ["0:2", "1:2"])
        self.assertEqual(result["min_mhz"], 1500)
        self.assertEqual(result["max_mhz"], 3200)
        self.assertEqual(result["below_max_readings"], 1)
        self.assertEqual(result["samples_with_cpu_change"], 1)
        self.assertEqual(result["samples_with_mhz_change"], 1)
        with self.assertRaisesRegex(ValueError, "unexpected CPU"):
            windows_summary(self.raw, "1:2", "high", None)
        with self.assertRaisesRegex(ValueError, "1500 MHz"):
            windows_summary(self.raw, "default", "high", 3000)

    def test_missing_frequency(self):
        self.row["windows_samples"][0] = [1, 2, 0, 0] + self.point
        self.write()
        result = windows_summary(self.raw, "1:2", "high", None)
        self.assertEqual(result["missing_mhz_readings"], 1)
        self.assertEqual(result["min_mhz"], 3200)
        with self.assertRaisesRegex(ValueError, "unknown MHz"):
            windows_summary(self.raw, "1:2", "high", 1000)

    def test_missing_or_invalid_evidence(self):
        with self.assertRaises(ValueError):
            windows_summary(self.raw, "1:2", "high", None)
        self.write()
        with self.assertRaisesRegex(ValueError, "QoS"):
            windows_summary(self.raw, "1:2", "default", None)
        for trace in (None, [self.point * 2], [self.point] * 2, [[-1] * 8] * 2):
            self.row["windows_samples"] = trace
            self.write()
            with self.subTest(trace=trace), self.assertRaises(ValueError):
                windows_summary(self.raw, "1:2", "high", None)

    def test_invalid_jsonl_record(self):
        for invalid in ("null", "[]", "{"):
            (self.raw / "extra.jsonl").write_text(invalid)
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "extra.jsonl:1"):
                windows_summary(self.raw, "default", "high", None)
