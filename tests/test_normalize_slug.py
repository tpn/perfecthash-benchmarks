# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Verify Linux CPU selection and metadata on mixed-core systems."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import normalize_slug as slug  # noqa: E402
import run_benchmark as runner  # noqa: E402


class LinuxHardwareTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        for number, midr, l2, khz in ((0, "0x410fd871", "512K", "2808000"),
                                     (5, "0x00000000411fd852", "2M", "3900000")):
            cpu = self.root / f"cpu{number}"
            for name, value in (("regs/identification/midr_el1", midr), ("cpufreq/cpuinfo_max_freq", khz)):
                path = cpu / name
                path.parent.mkdir(parents=True)
                path.write_text(value + "\n")
            for index, (kind, level, size) in enumerate((
                ("Data", "1", "64K"), ("Instruction", "1", "32K"),
                ("Unified", "2", l2), ("Unified", "3", "8192K"),
            )):
                cache = cpu / "cache" / f"index{index}"
                cache.mkdir(parents=True)
                for file, value in (("type", kind), ("level", level), ("size", size)):
                    (cache / file).write_text(value)

    def probe(self, *args, **kwargs):
        fallback = json.dumps({"cpus": [{"cpu": i, "modelname": f"Core {i}", "maxmhz": 1000} for i in (0, 5)]})
        with (patch.object(slug, "LINUX_CPU_ROOT", self.root),
              patch.object(slug.platform, "system", return_value="Linux"),
              patch.object(slug.platform, "machine", return_value="aarch64"),
              patch.object(slug, "_run_text", return_value=fallback)):
            return slug.detect_hardware(*args, **kwargs)

    def test_per_core_probes(self):
        for pin, name, l2, mhz in ((0, "A725", 512, 2808), (5, "X925", 2048, 3900)):
            with self.subTest(pin=pin):
                hw = self.probe(pin_cpu=pin)
                self.assertEqual(hw["cpu_model"], f"ARM Cortex-{name}")
                self.assertEqual(hw["platform_slug"], f"arm-cortex-{name.lower()}")
                self.assertEqual(hw["l1d_cache_bytes"], 64 * 1024)
                self.assertEqual(hw["l2_cache_bytes"], l2 * 1024)
                self.assertEqual(hw["l3_cache_bytes"], 8192 * 1024)
                self.assertEqual(hw["max_clock_mhz"], mhz)

    def test_overrides_keep_pinned_cache(self):
        hw = self.probe("custom-slug", "Custom", pin_cpu=5)
        self.assertEqual((hw["platform_slug"], hw["cpu_model"]), ("custom-slug", "Custom"))
        self.assertEqual(hw["l2_cache_bytes"], 2048 * 1024)

    def test_unavailable_or_other_implementer(self):
        cpu = self.root / "cpu5"
        (cpu / "cpufreq/cpuinfo_max_freq").unlink()
        (cpu / "cache/index2/size").write_text("unknown")
        (cpu / "regs/identification/midr_el1").write_text("0x420fd851")
        hw = self.probe(pin_cpu=5)
        self.assertEqual((hw["cpu_model"], hw["max_clock_mhz"]), ("Core 5", 1000))
        self.assertNotIn("l2_cache_bytes", hw)
        (cpu / "regs/identification/midr_el1").unlink()
        self.assertEqual(self.probe(pin_cpu=5)["cpu_model"], "Core 5")

    def test_model_survives_unavailable_clock(self):
        cpus = [{"cpu": 5, "modelname": "Core 5", "maxmhz": "-"}]
        with patch.object(slug, "_run_text", return_value=json.dumps({"cpus": cpus})):
            self.assertEqual(slug._lscpu(5), ("Core 5", None))
        rows = [{"field": "Model name:", "data": "Core"}, {"field": "CPU max MHz:", "data": "unknown"}]
        with patch.object(slug, "_run_text", return_value=json.dumps({"lscpu": rows})):
            self.assertEqual(slug._lscpu(None), ("Core", None))

    def test_placeholder_model_falls_back_to_summary(self):
        cpus = [{"cpu": "5", "modelname": "-", "maxmhz": "2808.0000"}]
        rows = [{"field": "Model name:", "data": "Valid Name"}]
        replies = [json.dumps({"cpus": cpus}), json.dumps({"lscpu": rows})]
        with patch.object(slug, "_run_text", side_effect=replies):
            self.assertEqual(slug._lscpu(5), ("Valid Name", None))
        rows[0]["data"] = "-"
        with patch.object(slug, "_run_text", return_value=json.dumps({"lscpu": rows})):
            self.assertEqual(slug._lscpu(None), ("", None))

    def test_pinned_cpuinfo_fallback(self):
        contents = "processor : 0\nmodel name : First\n\nprocessor : 5\nmodel name : Second\n"
        with (patch.object(slug.platform, "system", return_value="Linux"),
              patch.object(slug.platform, "machine", return_value="x86_64"),
              patch.object(slug, "LINUX_CPU_ROOT", self.root),
              patch.object(slug, "_lscpu", return_value=("", None)),
              patch.object(slug, "_sysfs", side_effect=lambda p: contents if p == Path("/proc/cpuinfo") else "")):
            self.assertEqual(slug.detect_hardware(pin_cpu=5)["cpu_model"], "Second")

    def test_older_lscpu_summary(self):
        rows = [{"field": "Model name:", "data": "Mixed A"}, {"field": "CPU max MHz:", "data": "2000"}]
        with patch.object(slug, "_run_text", return_value=json.dumps({"lscpu": rows})):
            self.assertEqual(slug._lscpu(5), ("Mixed A", 2000))
        rows.extend([{"field": "Model name:", "data": "Mixed B"}, {"field": "CPU max MHz:", "data": "3000"}])
        with patch.object(slug, "_run_text", return_value=json.dumps({"lscpu": rows})):
            self.assertEqual(slug._lscpu(5), ("", None))
            self.assertEqual(slug._lscpu(None), ("Mixed B", 3000))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux taskset")
    def test_runner_probes_explicit_and_automatic_pin(self):
        for flags, pin in ((["--pin-cpu", "00"], 0), ([], 5)):
            argv = ["run.py", "--github-user", "tester", *flags]
            with (self.subTest(pin=pin), patch.object(sys, "argv", argv),
                  patch.object(runner.shutil, "which", return_value="taskset"),
                  patch.object(os, "sched_getaffinity", return_value={0, 3, 5, 7}),
                  patch.object(runner, "detect_hardware", side_effect=StopIteration) as probe):
                with self.assertRaises(StopIteration):
                    runner.main()
                probe.assert_called_once_with(None, None, pin_cpu=pin)
