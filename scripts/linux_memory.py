# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Read aggregate Linux RAM telemetry without requesting elevated privileges."""
import os
from pathlib import Path
import re
import shutil

from linux_cpu import read_linux_file
from memory_info import normalize_type, rated_from_part, smbios_type, summarize_modules

DMI = Path("/sys/firmware/dmi/entries")
EDAC = Path("/sys/devices/system/edac/mc")
MEMORY = Path("/sys/devices/system/memory")
MEMINFO = Path("/proc/meminfo")


def _total_bytes(edac_bytes: int = 0) -> int | None:
    match = re.search(r"^MemTotal:\s+(\d+) kB$", read_linux_file(MEMINFO), re.M)
    usable = int(match[1]) * 1024 if match else None
    # EDAC sizes exclude address holes. Ignore partial controller coverage.
    if edac_bytes and (not usable or usable <= edac_bytes <= usable * 1.2):
        return edac_bytes
    try:
        block = int(read_linux_file(MEMORY / "block_size_bytes"), 16)
    except ValueError:
        return usable
    if block <= 0 or block & (block - 1):
        return usable
    total = 0
    for directory in MEMORY.glob("memory[0-9]*"):
        state = read_linux_file(directory / "state") or read_linux_file(directory / "online")
        if state in ("online", "1"):
            total += block
        elif state not in ("offline", "0"):
            return usable
    # Online blocks can straddle MMIO holes. Fall back to usable RAM
    # when the gap exceeds 20% or reaches a whole 2 GiB block.
    if usable and (total < usable or total > usable * 1.2 or total - usable >= 2 << 30):
        return usable
    return total or usable


def _module(raw: bytes) -> dict | None:
    """Decode a Type 17 memory device, respecting its formatted length."""
    if len(raw) < 2 or raw[0] != 17 or not 0x15 <= raw[1] <= len(raw):
        raise ValueError("invalid SMBIOS memory device")
    data = raw[:raw[1]]

    def number(offset: int, width: int = 2) -> int:
        if offset + width > len(data):
            return 0
        return int.from_bytes(data[offset:offset + width], "little")

    def speed(offset: int, extended: int) -> int | None:
        value = number(offset)
        return (number(extended, 4) if value == 0xffff else value) or None

    size = number(0x0c)
    if size == 0:
        return None
    if size == 0x7fff:
        capacity = (number(0x1c, 4) & 0x7fffffff) << 20
    elif size == 0xffff:
        capacity = None
    else:
        capacity = (size & 0x7fff) << (10 if size & 0x8000 else 20)

    kind = smbios_type(data[0x12])
    configured = speed(0x20, 0x58)
    module = {"capacity": capacity, "type": kind, "configured": configured, "speed": speed(0x15, 0x54)}
    index = number(0x1a, 1)
    if index:
        strings = raw[len(data):].split(b"\0")
        if index <= len(strings):
            module["grade"] = rated_from_part(strings[index - 1].decode("ascii", "replace"), kind, configured)
    return module


def _dump_records(text: str):
    """Recover Type 17 bytes from dmidecode --dump without a temporary file."""
    for block in text.split("\n\n"):
        _, found, rows = block.partition("Header and Data:")
        if not found:
            continue
        header, _, strings = rows.partition("Strings:")
        raw = bytearray.fromhex(header)
        lines = iter(strings.strip().splitlines())
        for line in lines:
            raw.extend(bytes.fromhex(line))
            if raw and raw[-1] == 0:
                next(lines, None)  # Skip the text rendering of this string.
        yield bytes(raw)


def _modules(run_text) -> list[dict]:
    try:
        # Avoid publishing a partial count if only some entries are readable.
        modules = [_module((entry / "raw").read_bytes()) for entry in DMI.glob("17-*")]
        if modules:
            return [m for m in modules if m]
    except (OSError, ValueError):
        pass
    if hasattr(os, "geteuid") and os.geteuid() == 0 and shutil.which("dmidecode"):
        try:
            dump = run_text(["dmidecode", "--type", "17", "--dump"])
            return [m for raw in _dump_records(dump) if (m := _module(raw))]
        except ValueError:
            pass
    return []


def linux_memory(run_text) -> dict:
    modules = _modules(run_text)
    if modules:
        return summarize_modules(modules, _total_bytes())

    # Some EDAC drivers identify ranks only. A DIMM can contain several.
    complete = True
    ranks = False
    installed = 0
    for path in EDAC.glob("mc[0-9]*/*"):
        if not re.fullmatch(r"(dimm|rank)[0-9]+", path.name):
            continue
        size = read_linux_file(path / "size")
        if not size.isdigit():
            complete = False
        elif int(size):
            ranks |= path.name.startswith("rank")
            installed += int(size) << 20
            kind = read_linux_file(path / "dimm_mem_type").removesuffix("-RAM")
            kind = re.sub(r"^(Registered|Unbuffered|Load-Reduced)-", "", kind)
            kind = kind.replace("Low-Power-", "LP").replace("High-bandwidth-memory-Gen", "HBM")
            modules.append({"type": normalize_type(kind)})
    total = _total_bytes(installed if complete else 0)
    if not complete or installed != total:
        # A subset of the controllers cannot establish host type or count.
        return summarize_modules([], total)
    info = summarize_modules(modules, total)
    if ranks:
        info.pop("memory_populated_dimms", None)
    return info
