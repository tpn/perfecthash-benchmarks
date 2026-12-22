# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Verify Linux sample parsing without relying on the host's cpufreq driver."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from linux_cpu import linux_summary  # noqa: E402


class LinuxCpuTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.raw = Path(directory.name)

    def write(self, samples, name="extra.jsonl"):
        row = {"status": "ok", "samples_ns": [100, 110], "linux_samples": samples}
        (self.raw / name).write_text(json.dumps(row) + '\n{"status":"unsupported"}\n')

    def test_missing_and_changing_clocks(self):
        for name in ("extra.jsonl", "aot.jsonl", "online.jsonl"):
            self.write([[5, 0, 5, 3000000], [5, 3000000, 5, 3900000]], name)
        result = linux_summary(self.raw, "5")
        self.assertEqual(result["observed_cpus"], [5])
        self.assertEqual(result["samples"], 6)
        self.assertEqual(result["missing_khz_readings"], 3)
        self.assertEqual(result["samples_with_khz_change"], 3)
        self.assertEqual((result["min_khz"], result["max_khz"]), (3000000, 3900000))

    def test_missing_cpufreq(self):
        self.write([[1, 0, 1, 0], [1, 0, 1, 0]])
        result = linux_summary(self.raw, "1")
        self.assertIsNone(result["min_khz"])
        self.assertIsNone(result["max_khz"])
        self.assertEqual(result["missing_khz_readings"], 4)

    def test_changed_cpu(self):
        self.write([[2, 0, 3, 0], [3, 0, 3, 0]])
        self.assertEqual(linux_summary(self.raw, "default")["samples_with_cpu_change"], 1)
        for pin in ("2", "3"):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                linux_summary(self.raw, pin)

    def test_invalid_endpoints(self):
        for bad in (None, [], [[2, 1, 2, 1]], [[2, 0]] * 2,
                    [[2, -1, 2, 0]] * 2, [[2, True, 2, 0]] * 2):
            self.write(bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                linux_summary(self.raw, "2")

    def test_invalid_jsonl_record(self):
        for invalid in ("null", "[]", "{"):
            (self.raw / "extra.jsonl").write_text(invalid)
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "extra.jsonl:1"):
                linux_summary(self.raw, "default")
