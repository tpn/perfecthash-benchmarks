# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Read aggregate Linux RAM telemetry without requesting elevated privileges."""
import os
from pathlib import Path
import re
import shutil

from linux_cpu import read_linux_file
from memory_info import summarize_modules, normalize_type, rated_from_part, smbios_type

DMI = Path("/sys/firmware/dmi/entries")
EDAC = Path("/sys/devices/system/edac/mc")
MEMORY = Path("/sys/devices/system/memory")
MEMINFO = Path("/proc/meminfo")


def _total_bytes() -> int | None:
    match = re.search(r"^MemTotal:\s+(\d+) kB$", read_linux_file(MEMINFO), re.M)
    usable = int(match[1]) * 1024 if match else None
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
    # Blocks can span holes. Prefer usable RAM when the discrepancy is
    # larger than a reasonable allowance for kernel and firmware reservations.
    if usable and not usable <= total <= usable * 1.2:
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
    total = _total_bytes()
    modules = _modules(run_text)
    if modules:
        return summarize_modules(modules, total)

    # Some EDAC drivers identify ranks only. A DIMM can contain several.
    count_known = True
    for path in EDAC.glob("mc[0-9]*/*"):
        if not re.fullmatch(r"(dimm|rank)[0-9]+", path.name):
            continue
        size = read_linux_file(path / "size")
        if not size.isdigit():
            count_known = False
        elif int(size):
            count_known &= path.name.startswith("dimm")
            kind = read_linux_file(path / "dimm_mem_type").removeprefix("Registered-").removeprefix("Unbuffered-")
            modules.append({"type": normalize_type(kind)})
    info = summarize_modules(modules, total)
    if not count_known:
        info.pop("memory_populated_dimms", None)
    return info
