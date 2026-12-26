# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Linux memory probing with synthetic firmware records and kernel files."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import linux_memory as linux  # noqa: E402
import normalize_slug as slug  # noqa: E402
import validate_submission as validator  # noqa: E402


def device(size=0x7fff, speed=4800, configured=4800):
    data = bytearray(0x22)
    data[:2] = [17, len(data)]
    struct.pack_into("<H", data, 0x0c, size)
    data[0x12] = 34
    struct.pack_into("<H", data, 0x15, speed)
    struct.pack_into("<I", data, 0x1c, 32768)
    struct.pack_into("<H", data, 0x20, configured)
    return data


class LinuxMemoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        for name in ("MEMORY", "MEMINFO", "DMI", "EDAC"):
            replacement = patch.object(linux, name, root / name)
            replacement.start()
            self.addCleanup(replacement.stop)
        self.run = Mock(return_value="")
        linux.MEMINFO.write_text("MemTotal:   1000000 kB\nMemFree:   12000 kB\n")

    def test_unprivileged_fallback(self):
        with (patch.object(linux.os, "geteuid", create=True, return_value=1000),
              patch.object(linux.shutil, "which", return_value="dmidecode")):
            self.assertEqual(linux.linux_memory(self.run), {"memory_total_bytes": 1000000 * 1024})
            self.run.assert_not_called()
            linux.MEMINFO.unlink()
            self.assertEqual(linux.linux_memory(self.run), {})

    def test_wsl_pin_and_guest_capacity(self):
        cpu_root = linux.MEMORY.parent / "cpu"
        cache = cpu_root / "cpu6/cache/index3"
        cache.mkdir(parents=True)
        for name, value in (("level", "3"), ("type", "Unified"), ("size", "32M")):
            (cache / name).write_text(value)
        with (patch.object(slug, "LINUX_CPU_ROOT", cpu_root),
              patch.object(slug.platform, "system", return_value="Linux"),
              patch.object(slug.platform, "release", return_value="microsoft"),
              patch.object(slug, "_lscpu", return_value=("Sample", None)),
              patch.object(linux.os, "geteuid", create=True, return_value=1000)):
            hw = slug.detect_hardware(pin_cpu="6")
        validator.validate_hardware(hw, "6")
        self.assertEqual(hw["os"], "WSL2")
        self.assertEqual(hw["memory_total_bytes"], 1000000 * 1024)
        self.assertEqual(hw["cache_scope"], "Linux cache records for the pinned logical processor")
        self.assertEqual(hw["l3_cache_bytes"], 32 << 20)

    def test_online_blocks_and_holes(self):
        for i, state in enumerate(("online", "offline", "online")):
            block = linux.MEMORY / f"memory{i}"
            block.mkdir(parents=True)
            (block / "state").write_text(state)
        (linux.MEMORY / "block_size_bytes").write_text("20000000")
        self.assertEqual(linux._total_bytes(), 1 << 30)
        (linux.MEMORY / "block_size_bytes").write_text("80000000")
        self.assertEqual(linux._total_bytes(), 1000000 * 1024)

    def test_online_blocks_straddle_mmio_hole(self):
        # Two partially populated 2 GiB blocks make 64 GiB look like 66.
        linux.MEMINFO.write_text(f"MemTotal: {63 << 20} kB")
        for i in range(33):
            path = linux.MEMORY / f"memory{i}"
            path.mkdir(parents=True)
            (path / "state").write_text("online")
        (linux.MEMORY / "block_size_bytes").write_text("80000000")
        self.assertEqual(linux._total_bytes(), 63 << 30)
        for i in range(2):
            path = linux.EDAC / "mc0" / f"rank{i}"
            path.mkdir(parents=True)
            (path / "size").write_text("32768")
        self.assertEqual(linux.linux_memory(self.run), {"memory_total_bytes": 64 << 30})
        (path / "size").unlink()
        self.assertEqual(linux.linux_memory(self.run), {"memory_total_bytes": 63 << 30})

    def test_readable_type17(self):
        populated = device()
        populated[0x1a] = 2
        populated.extend(b"ignored\0grade\0\0")
        for i, record in enumerate((populated, device(0), populated)):
            path = linux.DMI / f"17-{i}"
            path.mkdir(parents=True)
            (path / "raw").write_bytes(record)
        with (patch.object(linux.os, "geteuid", create=True, return_value=1000),
              patch.object(linux, "rated_from_part", return_value=6000) as infer):
            info = linux.linux_memory(self.run)
            infer.assert_called_with("grade", "DDR5", 4800)
        self.run.assert_not_called()
        self.assertEqual(info, {
            "memory_total_bytes": 64 << 30, "memory_type": "DDR5", "memory_populated_dimms": 2,
            "memory_configured_speed_mts": 4800, "memory_rated_speed_mts": 6000,
        })

    def test_optional_and_extended_values(self):
        old = device(8192)[:0x15]
        old[1] = len(old)
        module = linux._module(old + b"ignored\0\0")
        self.assertEqual(module["capacity"], 8 << 30)
        self.assertIsNone(module["speed"])
        self.assertIsNone(module["configured"])
        self.assertIsNone(linux._module(device(0xffff))["capacity"])
        hbm = device()
        hbm[0x12] = 0x24
        self.assertEqual(linux._module(hbm)["type"], "HBM3")
        data = device(0x8004, 0xffff, 0xffff)
        data.extend(bytes(0x5c - len(data)))
        data[1] = len(data)
        struct.pack_into("<II", data, 0x54, 5600, 5200)
        module = linux._module(data)
        self.assertEqual((module["capacity"], module["speed"], module["configured"]), (4096, 5600, 5200))

    def test_root_dump_and_malformed_record(self):
        path = linux.DMI / "17-0"
        path.mkdir(parents=True)
        (path / "raw").write_bytes(device()[:12])
        data = device(speed=5600)
        data[0x1a] = 1
        self.run.return_value = ("Header and Data:\n\t" + data.hex(" ") +
                                 "\n\tStrings:\n\t67 72 61 64 65 00\n\tgrade\n")
        with (patch.object(linux.os, "geteuid", create=True, return_value=0),
              patch.object(linux.shutil, "which", return_value="dmidecode")):
            info = linux.linux_memory(self.run)
            self.run.assert_called_once_with(["dmidecode", "--type", "17", "--dump"])
            self.assertEqual(info["memory_populated_dimms"], 1)
            self.assertEqual(info["memory_rated_speed_mts"], 5600)
            self.run.return_value = "Header and Data:\n\tbroken"
            self.assertEqual(linux.linux_memory(self.run), {"memory_total_bytes": 1000000 * 1024})

    def test_partial_edac_coverage(self):
        path = linux.EDAC / "mc0" / "dimm0"
        path.mkdir(parents=True)
        (path / "dimm_mem_type").write_text("Unbuffered-DDR4")
        for size in ("512", "2048", "unknown"):
            (path / "size").write_text(size)
            self.assertEqual(linux.linux_memory(self.run), {"memory_total_bytes": 1000000 * 1024})

    def test_edac_dimms_vs_ranks(self):
        for i in range(2):
            path = linux.EDAC / "mc0" / f"dimm{i}"
            path.mkdir(parents=True)
            (path / "size").write_text("512")
            (path / "dimm_mem_type").write_text("Registered-DDR5")
        info = linux.linux_memory(self.run)
        self.assertEqual((info["memory_type"], info["memory_populated_dimms"]), ("DDR5", 2))
        for label, expected in (("Low-Power-DDR4-RAM", "LPDDR4"), ("Load-Reduced-DDR4-RAM", "DDR4"),
                                ("High-bandwidth-memory-Gen2", "HBM2")):
            for path in (linux.EDAC / "mc0").glob("dimm*"):
                (path / "dimm_mem_type").write_text(label)
            self.assertEqual(linux.linux_memory(self.run)["memory_type"], expected)
        for path in sorted((linux.EDAC / "mc0").glob("dimm*")):
            (path / "dimm_mem_type").write_text("Registered-DDR5")
            path.rename(path.with_name("rank" + path.name[-1]))
        info = linux.linux_memory(self.run)
        self.assertEqual(info["memory_type"], "DDR5")
        self.assertNotIn("memory_populated_dimms", info)
