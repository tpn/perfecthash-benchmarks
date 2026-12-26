# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Cache sizes for the selected logical processor and system-wide L3 slices."""
import ctypes
from pathlib import Path
import re
import struct

from linux_cpu import read_linux_file

LINUX_CACHE_SCOPE = "Linux cache records for the pinned logical processor"
WINDOWS_CACHE_SCOPE = "Windows cache records for the pinned logical processor"


def _asymmetric_l3(sizes: list[int]) -> dict:
    if len(set(sizes)) < 2:
        return {}
    return {
        "asymmetric_l3": True,
        "l3_min_slice_bytes": min(sizes),
        "l3_max_slice_bytes": max(sizes),
        "l3_total_bytes": sum(sizes),
    }


def _linux_entries(cpu: Path, levels: tuple[str, ...]):
    for index in (cpu / "cache").glob("index*"):
        level = read_linux_file(index / "level")
        if level not in levels or read_linux_file(index / "type") not in ("Data", "Unified"):
            continue
        size = re.fullmatch(r"([0-9]+)([KMG]?)", read_linux_file(index / "size"))
        if size and int(size[1]):
            yield index, int(level), int(size[1]) * {"": 1, "K": 1024, "M": 1024**2, "G": 1024**3}[size[2]]


def linux_caches(cpu: Path) -> dict[int, int]:
    return {level: size for _, level, size in _linux_entries(cpu, ("1", "2", "3"))}


def linux_l3(cpu_root: Path) -> dict:
    # Each sharing CPU exposes the same cache. Use one identity scheme
    # throughout so a missing attribute cannot double-count a slice.
    records = [(index, size) for cpu in cpu_root.glob("cpu[0-9]*")
               for index, _, size in _linux_entries(cpu, ("3",))]
    for key in ("shared_cpu_list", "shared_cpu_map", "id"):
        slices = {}
        for index, size in records:
            identity = read_linux_file(index / key)
            if not identity or slices.setdefault(identity, size) != size:
                break
        else:
            return _asymmetric_l3(list(slices.values()))
    return {}


class _SystemInfo(ctypes.Structure):
    _fields_ = [
        ("dwOemId", ctypes.c_uint32),
        ("dwPageSize", ctypes.c_uint32),
        ("lpMinimumApplicationAddress", ctypes.c_void_p),
        ("lpMaximumApplicationAddress", ctypes.c_void_p),
        ("dwActiveProcessorMask", ctypes.c_size_t),
        ("dwNumberOfProcessors", ctypes.c_uint32),
        ("dwProcessorType", ctypes.c_uint32),
        ("dwAllocationGranularity", ctypes.c_uint32),
        ("wProcessorLevel", ctypes.c_uint16),
        ("wProcessorRevision", ctypes.c_uint16),
    ]


# SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX has a fixed header and a
# variable-length union. CACHE_RELATIONSHIP ends with GROUP_AFFINITY[].
_HEADER = struct.Struct("<II")
_CACHE = struct.Struct("<B3xII18xH")
_AFFINITY = struct.Struct("@PH6x")  # KAFFINITY is pointer-sized.


def _windows_records(data: bytes, pin: str | None) -> dict:
    if pin is not None:
        group, cpu = map(int, pin.split(":"))
    cores = 0
    slices = []
    selected = {1: set(), 2: set(), 3: set()}
    offset = 0
    while offset < len(data):
        if offset + _HEADER.size > len(data):
            return {}
        relation, length = _HEADER.unpack_from(data, offset)
        end = offset + length
        if length < _HEADER.size or end > len(data):
            return {}
        if relation == 0:  # RelationProcessorCore
            cores += 1
        elif relation == 2:  # RelationCache
            start = offset + _HEADER.size
            masks = start + _CACHE.size
            if masks > end:
                return {}
            level, size, kind, count = _CACHE.unpack_from(data, start)
            count = count or 1  # Older Windows had one mask and no GroupCount.
            if masks + count * _AFFINITY.size > end:
                return {}
            if level in selected and size and kind in (0, 2):  # Unified or data
                if level == 3:
                    slices.append(size)
                for i in range(count):
                    mask, number = _AFFINITY.unpack_from(data, masks + i * _AFFINITY.size)
                    if pin is None or (number == group and mask & (1 << cpu)):
                        selected[level].add(size)
                        break
        offset = end

    result = _asymmetric_l3(slices)
    if cores:
        result["physical_cpus"] = cores
    for level, key in ((1, "l1d_cache_bytes"), (2, "l2_cache_bytes"), (3, "l3_cache_bytes")):
        if level == 3 and pin is None and slices:
            result[key] = sum(slices)
        elif len(selected[level]) == 1:
            result[key] = next(iter(selected[level]))
            if pin is not None:
                result["cache_scope"] = WINDOWS_CACHE_SCOPE
    return result


def windows_topology(pin: str | None) -> dict:
    """Collect page and cache sizes for a canonical group:CPU pin or the system."""
    result = {}
    try:
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        info = _SystemInfo()
        kernel.GetSystemInfo.argtypes = [ctypes.POINTER(_SystemInfo)]
        kernel.GetSystemInfo.restype = None
        kernel.GetSystemInfo(ctypes.byref(info))
        if info.dwPageSize:
            result["page_size_bytes"] = info.dwPageSize

        query = kernel.GetLogicalProcessorInformationEx
        query.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
        query.restype = ctypes.c_int
        relation_all = 0xffff
        length = ctypes.c_uint32()
        if query(relation_all, None, ctypes.byref(length)) or ctypes.get_last_error() != 122:
            return result  # Expected ERROR_INSUFFICIENT_BUFFER.
        buffer = ctypes.create_string_buffer(length.value)
        if query(relation_all, buffer, ctypes.byref(length)):
            result.update(_windows_records(buffer[:length.value], pin))
    except (AttributeError, OSError):
        pass
    return result
