# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Exercise Windows processor groups and Linux shared cache accounting."""
import ctypes
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import cache_topology as topology  # noqa: E402

KIB = 1024
MIB = KIB**2
ASYMMETRIC = {
    "asymmetric_l3": True,
    "l3_min_slice_bytes": 32 * MIB,
    "l3_max_slice_bytes": 96 * MIB,
    "l3_total_bytes": 128 * MIB,
}


def record(relation, payload):
    return struct.pack("<II", relation, 8 + len(payload)) + payload


def affinity(group, mask):
    return struct.pack("@PHHHH", mask, group, 0, 0, 0)


def cache(level, size, groups, *, kind=0, legacy=False):
    header = struct.pack("<BBHII18xH", level, 8, 64, size, kind, 0 if legacy else len(groups))
    return record(2, header + b"".join(affinity(*group) for group in groups))


class WindowsTopologyTests(unittest.TestCase):
    def probe(self, records, pin=None, *, success=True):
        def query(relation, buffer, length):
            self.assertEqual(relation, 0xffff)
            length = ctypes.cast(length, ctypes.POINTER(ctypes.c_uint32))
            if buffer is None:
                self.assertEqual(length[0], 0)
                length[0] = len(records)
                return False
            self.assertEqual(length[0], len(records))
            ctypes.memmove(buffer, records, len(records))
            return success

        def system_info(pointer):
            ctypes.cast(pointer, ctypes.POINTER(ctypes.c_uint32))[1] = 4096

        with (patch.object(ctypes, "WinDLL", create=True) as dll,
              patch.object(ctypes, "get_last_error", create=True, return_value=122)):
            dll.return_value.GetSystemInfo.side_effect = system_info
            dll.return_value.GetLogicalProcessorInformationEx.side_effect = query
            return topology.windows_topology(pin)

    def test_7950x3d(self):
        records = record(3, bytes(40))  # Package
        for number in range(16):
            mask = 3 << (number * 2)
            records += record(0, struct.pack("<BB20xH", 1, 0, 1) + affinity(0, mask))
            records += cache(1, 32 * KIB, [(0, mask)], kind=2)
            records += cache(1, 64 * KIB, [(0, mask)], kind=1)  # Instruction
            records += cache(2, MIB, [(0, mask)])
        records += cache(3, 96 * MIB, [(0, 0xffff)], legacy=True)
        records += cache(3, 32 * MIB, [(0, 0xffff0000)])
        for pin, l3 in (("0:10", 96), ("0:26", 32), (None, 128)):
            with self.subTest(pin=pin):
                expected = dict(ASYMMETRIC, physical_cpus=16, page_size_bytes=4096,
                                l1d_cache_bytes=32 * KIB, l2_cache_bytes=MIB, l3_cache_bytes=l3 * MIB)
                if pin:
                    expected["cache_scope"] = "Windows cache records for the pinned logical processor"
                self.assertEqual(self.probe(records, pin), expected)

    def test_groups_and_nonuniform_private_caches(self):
        high_cpu = 8 * ctypes.sizeof(ctypes.c_void_p) - 1
        groups = [(0, 1 << high_cpu), (1, 1 << high_cpu)]
        records = cache(3, 32 * MIB, groups)
        for group, mask in groups:
            records += record(0, struct.pack("<BB20xH", 0, 0, 1) + affinity(group, mask))
            records += cache(1, (32 + group * 16) * KIB, [(group, mask)], kind=2)
            records += cache(2, (1 + group) * MIB, [(group, mask)])
        self.assertEqual(self.probe(records), dict(page_size_bytes=4096, physical_cpus=2, l3_cache_bytes=32 * MIB))
        pinned = self.probe(records, f"1:{high_cpu}")
        self.assertEqual(pinned["l1d_cache_bytes"], 48 * KIB)
        self.assertEqual(pinned["l2_cache_bytes"], 2 * MIB)
        self.assertEqual(pinned["l3_cache_bytes"], 32 * MIB)
        self.assertEqual(self.probe(records, "2:0"), dict(page_size_bytes=4096, physical_cpus=2))

    def test_symmetric_unpinned(self):
        records = cache(3, 32 * MIB, [(0, 0x0f)]) + cache(3, 32 * MIB, [(0, 0xf0)])
        self.assertEqual(self.probe(records), dict(page_size_bytes=4096, l3_cache_bytes=64 * MIB))

    def test_unavailable_or_truncated(self):
        valid = cache(3, 32 * MIB, [(0, 1)])
        self.assertEqual(self.probe(valid, success=False), {"page_size_bytes": 4096})
        for truncated in (valid[:-1], valid + bytes(8), valid + bytes(3), record(2, bytes(32))):
            self.assertEqual(self.probe(truncated), {"page_size_bytes": 4096})


class LinuxTopologyTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def slice(self, cpus, size, key="shared_cpu_list"):
        for cpu in cpus:
            index = self.root / f"cpu{cpu}" / "cache" / "index3"
            index.mkdir(parents=True)
            values = {"type": "Unified", "level": "3", "size": size}
            if key:
                values[key] = str(cpus[0]) if key == "id" else ",".join(map(str, cpus))
            for name, value in values.items():
                (index / name).write_text(value + "\n")

    def test_shared_caches_count_once(self):
        self.slice([0, 10], "98304K")
        self.slice([16, 26], "32M")
        self.assertEqual(topology.linux_l3(self.root), ASYMMETRIC)
        self.assertEqual(topology.linux_caches(self.root / "cpu10"), {3: 96 * MIB})
        self.assertEqual(topology.linux_caches(self.root / "cpu26"), {3: 32 * MIB})

    def test_repeated_sizes_and_missing_identity(self):
        self.slice([0, 1], "32M", "id")
        self.slice([2, 3], "32M", "id")
        self.assertEqual(topology.linux_l3(self.root), {})
        self.slice([4, 5], "96M", "id")
        self.assertEqual(topology.linux_l3(self.root), dict(ASYMMETRIC, l3_total_bytes=160 * MIB))
        self.slice([6], "32M", None)
        self.assertEqual(topology.linux_l3(self.root), {})
