# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Compile the native CPU recorder and parse its output with the benchmark runner."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().with_name("native_cpu.c")
sys.path.insert(0, str(SOURCE.parents[1] / "scripts"))
from linux_cpu import linux_summary  # noqa: E402
from windows_cpu import windows_summary  # noqa: E402


class NativeCpuTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform in ("linux", "win32"), "Linux or Windows only")
    def test_native_samples(self):
        windows = sys.platform == "win32"
        compiler = "cl.exe" if windows else "cc"
        if not shutil.which(compiler):
            if os.environ.get("GITHUB_ACTIONS") == "true":
                self.fail(f"{compiler} is required in CI")
            self.skipTest(f"{compiler} unavailable")

        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory)
            program = raw / ("native_cpu.exe" if windows else "native_cpu")
            flags = (["/nologo", "/std:c11", f"/Fe{program}"] if windows
                     else ["-std=c11", "-o", program])
            subprocess.run([compiler, *flags, SOURCE], cwd=raw, check=True)
            env = os.environ.copy()
            env.pop("PH_BENCH_WINDOWS_CPU", None)
            env.pop("PH_BENCH_WINDOWS_QOS", None)
            with (raw / "extra.jsonl").open("wb") as output:
                subprocess.run([program], cwd=raw, env=env, check=True,
                               stdout=output, stderr=subprocess.PIPE)
            if windows:
                simulated = subprocess.check_output([program, "simulate"], cwd=raw, env=env)
                stable, migrated = json.loads(simulated)["windows_samples"]
                self.assertEqual(stable, [1, 3, 1003, 2003] * 2)
                self.assertEqual(migrated, [1, 3, 0, 0, 1, 4, 0, 0])
                pinned = subprocess.run([program, "pinned"], cwd=raw, env=env, capture_output=True)
                self.assertEqual(pinned.returncode, 78)
                self.assertIn(b"changed during power query", pinned.stderr)
                result = windows_summary(raw, "default", "default", None)
                self.assertGreaterEqual(result["missing_mhz_readings"], 2)
                pin = result["observed_cpus"][0]
                env.update(PH_BENCH_WINDOWS_CPU=pin, PH_BENCH_WINDOWS_QOS="high")
                with (raw / "extra.jsonl").open("wb") as output:
                    subprocess.run([program], cwd=raw, env=env, check=True,
                                   stdout=output, stderr=subprocess.PIPE)
                result = windows_summary(raw, pin, "high", None)
                self.assertEqual(result["observed_cpus"], [pin])
                # A bad pin must fail before a sample can be published.
                env["PH_BENCH_WINDOWS_CPU"] = "invalid"
                invalid = subprocess.run([program], cwd=raw, env=env, capture_output=True)
                self.assertEqual(invalid.returncode, 78)
            else:
                result = linux_summary(raw, "default")
                self.assertGreaterEqual(result["missing_khz_readings"], 2)
            self.assertEqual(result["samples"], 2)
