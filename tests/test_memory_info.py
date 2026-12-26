# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Exercise memory probes with synthetic device data and partial OS responses."""
from contextlib import redirect_stderr, redirect_stdout
import ctypes
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import memory_info as memory  # noqa: E402
import normalize_slug as slug  # noqa: E402
import run_benchmark as runner  # noqa: E402
import validate_submission as validator  # noqa: E402


class WindowsMemoryTests(unittest.TestCase):
    def test_speed_grades(self):
        # Synthetic fragments exercise grade positions without a device identifier.
        for fragment, kind, expected in (
            ("KF560C", "DDR5", 6000), ("kf432c ", "DDR4", 3200),
            ("F5-6000", "DDR5", 6000), ("F4-3600", "DDR4", 3600),
            ("CMK0GX5M0B6000", "DDR5", 6000), ("CT0G56C0U5", "DDR5", 5600),
            ("CP0G5600", "DDR5", 5600),
            ("KF426C", "DDR4", None), ("KF585C", "DDR5", None),
            ("F4-5600", "DDR4", None), ("KF530C", "DDR5", None),
            ("F5-12001", "DDR5", None), ("F5-4800", "DDR4", None),
            ("other6000", "DDR5", None), ("F5-6000", None, None),
        ):
            with self.subTest(fragment=fragment):
                self.assertEqual(memory.rated_from_part(fragment, kind, None), expected)
        self.assertIsNone(memory.rated_from_part("KF560C", "DDR5", 6400))

    @unittest.skipUnless(os.name == "nt", "Windows PowerShell")
    def test_cim_projection(self):
        # Replace the CIM cmdlet, then execute the same PowerShell projection.
        mock = """
function Get-CimInstance($ClassName, $Property) {
    if ($ClassName -eq 'Win32_PhysicalMemory') {
        [pscustomobject]@{ Capacity = 32GB; ConfiguredClockSpeed = 4800; Speed = 4800
                          SMBIOSMemoryType = 34; PartNumber = 'KF560C'; Other = 'private' }
    }
}
"""
        def run(cmd):
            # This tests the projection with a fake cmdlet. Check the
            # production timeout separately without depending on CI load.
            raw = subprocess.check_output([*cmd[:-1], mock + cmd[-1]], text=True,
                                          stdin=subprocess.DEVNULL, timeout=15)
            self.assertNotIn("KF560C", raw)
            self.assertNotIn("private", raw)
            return raw

        self.assertEqual(memory.windows_cim(run)["memory_rated_speed_mts"], 6000)

    def test_pinned_7950x3d(self):
        row = dict(Capacity=str(32 << 30), SMBIOSMemoryType=34, ConfiguredClockSpeed=4800,
                   Speed=4800, Grade=6000, Other="private")
        payload = dict(Name=" AMD Ryzen 9 7950X3D ", MaxClockSpeed=4201, Modules=[row, row])
        for pin in ("0:10", "10", 10):
            with (self.subTest(pin=pin), patch.object(slug.platform, "system", return_value="Windows"),
                  patch.object(slug, "_run_text", return_value=json.dumps(payload)) as cim,
                  patch.object(slug, "windows_topology", return_value={"l3_cache_bytes": 96 << 20}) as topology):
                info = slug.detect_hardware(pin_cpu=pin)
                validator.validate_hardware(info, "0:10")
                topology.assert_called_once_with("0:10")
                cim.assert_called_once()
                self.assertIn("-NonInteractive", cim.call_args.args[0])
                self.assertEqual(info["cpu_model"], payload["Name"].strip())
                self.assertEqual(info["max_clock_mhz"], 4201)
                self.assertEqual(info["l3_cache_bytes"], 96 << 20)
                self.assertEqual({k: v for k, v in info.items() if k.startswith("memory_")}, {
                    "memory_total_bytes": 64 << 30, "memory_populated_dimms": 2, "memory_type": "DDR5",
                    "memory_configured_speed_mts": 4800, "memory_rated_speed_mts": 6000,
                })
                self.assertNotIn("private", json.dumps(info))

    def test_cim_type_and_unknown_speeds(self):
        for code, kind in ((0, None), (24, "DDR3"), (26, "DDR4"), (27, None), (28, None),
                           (29, "LPDDR3"), (30, "LPDDR4"), (35, "LPDDR5"), (36, "LPDDR5X")):
            with self.subTest(code=code):
                row = dict(Capacity=8 << 30, SMBIOSMemoryType=code, Speed=65535, ConfiguredClockSpeed=0)
                result = memory.windows_cim(lambda cmd: json.dumps({"Modules": [row]}))
                self.assertEqual(result.get("memory_type"), kind)
                self.assertNotIn("memory_rated_speed_mts", result)
                self.assertNotIn("memory_configured_speed_mts", result)

    @patch.dict(sys.modules, winreg=None)
    def test_vm_and_unavailable_cim(self):
        vm = dict(Modules=[], TotalPhysicalMemory=2 << 30)
        self.assertEqual(memory.windows_cim(lambda cmd: json.dumps(vm)), {"memory_total_bytes": 2 << 30})

        def installed(ptr):
            ctypes.cast(ptr, ctypes.POINTER(ctypes.c_uint64))[0] = 4 << 20
            return True

        with patch.object(ctypes, "WinDLL", create=True) as dll:
            dll.return_value.GetPhysicallyInstalledSystemMemory.side_effect = installed
            self.assertEqual(memory.windows_cim(lambda cmd: ""), {"memory_total_bytes": 4 << 30})
            dll.side_effect = OSError
            self.assertEqual(memory.windows_cim(lambda cmd: "malformed"), {})

    def test_brand_survives_cim_timeout(self):
        registry = MagicMock()
        registry.QueryValueEx.return_value = (" AMD Ryzen 9 7950X3D ", 1)
        with (patch.dict(sys.modules, winreg=registry), patch.object(memory, "_installed_bytes", return_value=None),
              patch.object(slug.platform, "system", return_value="Windows"),
              patch.object(slug.platform, "machine", return_value="AMD64"),
              patch.object(slug, "windows_topology", return_value={}), redirect_stderr(StringIO()) as stderr,
              patch.object(slug.subprocess, "check_output", side_effect=slug.subprocess.TimeoutExpired("probe", 3)) as ps):
            info = slug.detect_hardware()
            self.assertIn("CIM unavailable", stderr.getvalue())
            self.assertEqual(ps.call_count, 1)
            self.assertEqual(ps.call_args.kwargs["timeout"], 3)
            self.assertEqual(ps.call_args.kwargs["stdin"], subprocess.DEVNULL)
            self.assertEqual(info["cpu_model"], "AMD Ryzen 9 7950X3D")
            self.assertEqual(info["platform_slug"], "amd-ryzen-9-7950x3d")
            registry.QueryValueEx.side_effect = OSError
            self.assertEqual(memory.windows_cim(lambda cmd: ""), {})

    def test_mixed_devices(self):
        mixed = memory.summarize_modules([dict(type="DDR4", configured=3200, speed=3200),
                                          dict(type="DDR5", configured=4800, speed=5600)])
        self.assertEqual(mixed, {"memory_populated_dimms": 2, "memory_rated_speed_mts": 5600})
        for rates in ((6400,), (4800, 6400)):
            overclocked = memory.summarize_modules([dict(configured=rate, speed=4800) for rate in rates])
            self.assertNotIn("memory_rated_speed_mts", overclocked)

    def test_cli(self):
        with (patch.object(slug.platform, "system", return_value="Windows"),
              patch.object(slug, "detect_hardware", return_value={}) as probe,
              patch.object(sys, "argv", ["probe", "--probe-json", "--pin-cpu", "26"]),
              redirect_stdout(StringIO()), redirect_stderr(StringIO())):
            slug.main()
            probe.assert_called_once_with(pin_cpu="0:26")
            sys.argv[-1] = "0:64"
            with self.assertRaises(SystemExit):
                slug.main()

    def test_runner_warning_and_resolved_affinity(self):
        for configured, rated, warn in ((4800, 6000, True), (6000, 6000, False), (4800, None, False),
                                        (None, 6000, False)):
            hw = dict(platform_slug="sample", memory_configured_speed_mts=configured, memory_rated_speed_mts=rated)
            argv = ["run", "--github-user", "example", "--pin-cpu", "10"]
            with (self.subTest(configured=configured, rated=rated), patch.object(sys, "argv", argv),
                  patch.object(runner, "os", SimpleNamespace(name="nt")), patch.object(sys, "platform", "win32"),
                  patch.object(runner, "detect_hardware", return_value=hw) as probe,
                  patch.object(runner, "ROOT") as root, redirect_stderr(StringIO()) as stderr):
                root.__truediv__.side_effect = StopIteration
                with self.assertRaises(StopIteration):
                    runner.main()
                probe.assert_called_once_with(None, None, pin_cpu="0:10")
                if warn:
                    self.assertRegex(stderr.getvalue(), r"WARNING: .*4800 MT/s.*6000 MT/s.*XMP/EXPO")
                else:
                    self.assertNotIn("WARNING", stderr.getvalue())


class MacMemoryTests(unittest.TestCase):
    def probe(self, groups):
        run = Mock(side_effect=[str(16 << 30), json.dumps({"SPMemoryDataType": groups})])
        result = memory.macos_memory(run)
        self.assertEqual(run.call_args_list[0].args[0], ["sysctl", "-n", "hw.memsize"])
        self.assertEqual(run.call_args_list[1].args[0], ["system_profiler", "SPMemoryDataType", "-json"])
        return result

    def test_apple_silicon_aggregate(self):
        for kind in ("LPDDR5", "LPDDR5X", "Unified"):
            self.assertEqual(self.probe([{"dimm_type": kind, "dimm_manufacturer": "private"}]),
                             {"memory_type": kind, "memory_total_bytes": 16 << 30})
        for groups in ([], [dict(dimm_type="Unknown")], 1):
            self.assertEqual(self.probe(groups), {"memory_total_bytes": 16 << 30})

    def test_darwin_probe(self):
        def run(cmd):
            if cmd[-1] == "hw.memsize":
                return str(16 << 30)
            if cmd[0] == "system_profiler":
                return json.dumps({"SPMemoryDataType": [{"dimm_type": "LPDDR5X"}]})
            return ""

        with (patch.object(slug.platform, "system", return_value="Darwin"),
              patch.object(slug, "_run_text", side_effect=run)):
            hw = slug.detect_hardware()
        validator.validate_hardware(hw, "default")
        self.assertEqual(hw["os"], "macOS")
        self.assertEqual(hw["memory_total_bytes"], 16 << 30)
        self.assertEqual(hw["memory_type"], "LPDDR5X")
        self.assertNotIn("memory_configured_speed_mts", hw)

    def test_intel_banks(self):
        bank = dict(dimm_size="8 GB", dimm_type="DDR4", dimm_speed="2667 MHz")
        rows = [bank, {"dimm_size": "Empty"}, dict(bank, dimm_speed="2667 MT/s")]
        self.assertEqual(self.probe([{"_items": rows}]), {
            "memory_total_bytes": 16 << 30, "memory_type": "DDR4", "memory_populated_dimms": 2,
            "memory_configured_speed_mts": 2667,
        })
