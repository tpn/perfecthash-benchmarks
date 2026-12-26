# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Reduce memory probes to public capacity, technology, count and transfer rates."""
import ctypes
import json
import re
import sys

MEMORY_TYPES = frozenset({
    "DDR3", "DDR4", "DDR5", "LPDDR3", "LPDDR4", "LPDDR4X", "LPDDR5", "LPDDR5X",
    "HBM", "HBM2", "HBM2e", "HBM3", "HBM3e", "Unified",
})
SMBIOS_TYPES = {
    24: "DDR3", 26: "DDR4", 27: "LPDDR", 28: "LPDDR2", 29: "LPDDR3", 30: "LPDDR4",
    32: "HBM", 33: "HBM2", 34: "DDR5", 35: "LPDDR5", 36: "HBM3",
}
MAX_MEMORY_BYTES = 2**60
MAX_MODULES = 65535
SPEED_RANGE = (100, 32000)


def normalize_type(value: object) -> str | None:
    if isinstance(value, str):
        label = value.strip().upper().replace("-", "")
        return next((kind for kind in MEMORY_TYPES if kind.upper() == label), None)
    return None


def smbios_type(code: int | None) -> str | None:
    return SMBIOS_TYPES.get(code)


def _number(value: object, lower: int = 1, upper: int = MAX_MEMORY_BYTES) -> int | None:
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,19}", value):
        value = int(value)
    return value if type(value) is int and lower <= value <= upper else None


_GRADE_RANGES = {"DDR4": (1600, 5333), "DDR5": (3200, 12000)}


def _grade_patterns(kind: str) -> tuple[tuple[str, int], ...]:
    """Share anchored product family rules with the private CIM projection."""
    gen = kind[-1]
    # Only use unambiguous hundred-MT/s bins. Some short Kingston codes
    # truncate fractional hundreds, e.g. DDR4-2666 is encoded as 26.
    bins = "24|30|32|36|40|44|46|48|50" if kind == "DDR4" else "48|[5-9][02468]|1[01][02468]|120"
    return (
        (rf"^KF{gen}({bins})[A-Z]", 100),
        (rf"^F{gen}-([0-9]{{4,5}})(?![0-9])", 1),
        (rf"^CM[A-Z][0-9]+GX{gen}M[0-9]+[A-Z]?([0-9]{{4,5}})(?![0-9])", 1),
        (rf"^C[TP](?:[0-9]+K)?[0-9]+G({bins})[A-Z][0-9]+[A-Z]{gen}", 100),
        (rf"^C[TP](?:[0-9]+K)?[0-9]+G(?:[A-Z]{gen})?([0-9]{{4,5}})(?![0-9])", 1),
    )


def _grade(value: object, kind: str | None, configured: int | None) -> int | None:
    if kind in _GRADE_RANGES:
        speed = _number(value, *_GRADE_RANGES[kind])
        if speed and speed >= (configured or 0):
            return speed
    return None


def rated_from_part(part: str, kind: str | None, configured: int | None) -> int | None:
    if kind in _GRADE_RANGES:
        for pattern, scale in _grade_patterns(kind):
            match = re.match(pattern, part.strip().upper())
            if match:
                return _grade(int(match[1]) * scale, kind, configured)
    return None


def summarize_modules(modules: list[dict], total_bytes: int | None = None) -> dict:
    """Use complete module capacities in preference to an OS estimate."""
    result = {}
    capacities = [_number(m.get("capacity")) for m in modules]
    if capacities and all(capacities):
        total_bytes = sum(capacities)
    if total := _number(total_bytes):
        result["memory_total_bytes"] = total
    if count := _number(len(modules), 1, MAX_MODULES):
        result["memory_populated_dimms"] = count

    types = {normalize_type(m.get("type")) for m in modules} - {None}
    if len(types) == 1:
        result["memory_type"] = types.pop()
    configured = {_number(m.get("configured"), *SPEED_RANGE) for m in modules} - {None}
    if len(configured) == 1:
        result["memory_configured_speed_mts"] = next(iter(configured))
    rated = max((_number(m.get(k), *SPEED_RANGE) or 0 for m in modules
                 for k in ("speed", "grade")), default=0)
    if rated and rated >= max(configured, default=0):
        result["memory_rated_speed_mts"] = rated
    return result


def _cim_command() -> str:
    rules = []
    for code in (26, 34):
        for regex, scale in _grade_patterns(SMBIOS_TYPES[code]):
            rules.append(f"if (!$grade -and $_.SMBIOSMemoryType -eq {code} -and $part -match '{regex}') "
                         f"{{ $grade = [int]$Matches[1] * {scale} }}")
    return """
$ErrorActionPreference = 'SilentlyContinue'
$cpu = Get-CimInstance Win32_Processor -Property Name,MaxClockSpeed | Select-Object -First 1
$modules = @(Get-CimInstance Win32_PhysicalMemory -Property Capacity,SMBIOSMemoryType,Speed,ConfiguredClockSpeed,PartNumber |
    Where-Object { $_.Capacity -gt 0 } | ForEach-Object {
        $part = ([string]$_.PartNumber).Trim()
        $grade = 0
        """ + "\n        ".join(rules) + """
        $part = $null
        @{ Capacity = $_.Capacity; SMBIOSMemoryType = $_.SMBIOSMemoryType; Speed = $_.Speed
           ConfiguredClockSpeed = $_.ConfiguredClockSpeed; Grade = $grade }
    })
if (!$modules.Count) {
    $total = (Get-CimInstance Win32_ComputerSystem -Property TotalPhysicalMemory).TotalPhysicalMemory
}
@{ Name = $cpu.Name; MaxClockSpeed = $cpu.MaxClockSpeed; Modules = $modules
   TotalPhysicalMemory = $total } | ConvertTo-Json -Depth 3 -Compress
"""


def _installed_bytes() -> int | None:
    """Capacity can still be available if the CIM service times out."""
    try:
        installed = ctypes.WinDLL("kernel32").GetPhysicallyInstalledSystemMemory
        installed.argtypes = [ctypes.POINTER(ctypes.c_uint64)]
        installed.restype = ctypes.c_int
        kib = ctypes.c_uint64()
        if installed(ctypes.byref(kib)):
            return _number(kib.value * 1024)
    except (AttributeError, OSError):
        pass
    return None


def _processor_name() -> str:
    """Preserve the brand and platform slug even when CIM times out."""
    try:
        import winreg

        key = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as cpu:
            value, _ = winreg.QueryValueEx(cpu, "ProcessorNameString")
            return value.strip() if isinstance(value, str) else ""
    except (ImportError, OSError):
        return ""


def windows_cim(run_text) -> dict:
    text = run_text(["powershell", "-NoProfile", "-NonInteractive", "-Command", _cim_command()])
    try:
        data = json.loads(text)
    except ValueError:
        data = {}
    if not isinstance(data, dict) or not data:
        print("Windows CIM unavailable. Processor and memory details may be incomplete.", file=sys.stderr)
        data = {}
    modules = []
    rows = data.get("Modules")
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or not (capacity := _number(row.get("Capacity"))):
            continue
        code = _number(row.get("SMBIOSMemoryType"))
        # The benchmark's Windows convention treats 36 as LPDDR5X.
        # Keep it local to CIM, since raw SMBIOS type 0x24 denotes HBM3.
        kind = "LPDDR5X" if code == 36 else smbios_type(code)
        configured = _number(row.get("ConfiguredClockSpeed"), *SPEED_RANGE)
        modules.append(dict(capacity=capacity, type=kind, speed=row.get("Speed"),
                            configured=configured, grade=_grade(row.get("Grade"), kind, configured)))
    result = summarize_modules(modules, data.get("TotalPhysicalMemory"))
    if "memory_total_bytes" not in result and (total := _installed_bytes()):
        result["memory_total_bytes"] = total
    name = data["Name"].strip() if isinstance(data.get("Name"), str) else ""
    if model := name or _processor_name():
        result["cpu_model"] = model
    if mhz := _number(data.get("MaxClockSpeed"), 1, 100000):
        result["max_clock_mhz"] = mhz
    return result


def macos_memory(run_text) -> dict:
    total = _number(run_text(["sysctl", "-n", "hw.memsize"]))
    try:
        data = json.loads(run_text(["system_profiler", "SPMemoryDataType", "-json"]))
    except ValueError:
        data = {}
    groups = data.get("SPMemoryDataType") if isinstance(data, dict) else None
    modules = []
    aggregate = False
    for group in groups if isinstance(groups, list) else []:
        if not isinstance(group, dict):
            continue
        # Apple Silicon reports one aggregate record. Intel exposes banks,
        # including empty slots, under _items.
        banks = group.get("_items")
        aggregate |= not isinstance(banks, list)
        for row in banks if isinstance(banks, list) else [group]:
            if not isinstance(row, dict):
                continue
            size = str(row.get("dimm_size", ""))
            if size and not re.match(r"^[1-9][0-9]*\s*[KMGT]B$", size, re.I):
                continue
            kind = normalize_type(row.get("dimm_type"))
            speed = re.fullmatch(r"([0-9]+)\s*(?:MHz|MT/s)?", str(row.get("dimm_speed", "")), re.I)
            if kind or speed or size:
                modules.append(dict(type=kind, configured=speed[1] if speed else None))
    result = summarize_modules(modules, total)
    if aggregate:
        result.pop("memory_populated_dimms", None)
    return result
