#!/usr/bin/env python3
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Normalize CPU/platform names into human-friendly directory slugs and probe sanitized hardware metadata."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

LINUX_CPU_ROOT = Path("/sys/devices/system/cpu")


def normalize_cpu_slug(raw_cpu: str) -> str:
    """Convert a raw CPU brand string into a clean, canonical kebab-case slug."""
    s = raw_cpu.strip()
    low = s.lower()

    # Apple Silicon (M1..M9, Base / Pro / Max / Ultra)
    m = re.search(r"\bapple\s+(m\d+)(?:\s+(pro|max|ultra))?\b", low)
    if m:
        parts = ["apple", m.group(1)]
        if m.group(2):
            parts.append(m.group(2))
        return "-".join(parts)

    # Qualcomm Snapdragon X
    if "snapdragon" in low:
        if "elite" in low:
            return "qualcomm-snapdragon-x-elite"
        if "plus" in low:
            return "qualcomm-snapdragon-x-plus"

    # Strip noise tokens common in x86 / ARM CPUID strings
    cleaned = low
    for token in (
        "(r)", "(tm)", "processor", "cpu", "with radeon graphics",
        "sixteen-core", "twelve-core", "eight-core", "six-core", "quad-core",
    ):
        cleaned = cleaned.replace(token, " ")
    # Remove "@ 3.30GHz" and trailing "32-cores" / "64-core"
    cleaned = re.sub(r"@\s*\d+(?:\.\d+)?\s*[gm]hz", " ", cleaned)
    cleaned = re.sub(r"\b\d+\s*-\s*cores?\b", " ", cleaned)
    cleaned = re.sub(r"\b\d+th\s+gen\b", " ", cleaned)
    cleaned = re.sub(r"\bryzen\s+threadripper\b", "threadripper", cleaned)
    cleaned = re.sub(r"[^a-z0-9]+", "-", cleaned).strip("-")
    cleaned = re.sub(r"-+", "-", cleaned)
    return cleaned or "unknown-cpu"


def _run_text(cmd: list[str]) -> str:
    try:
        return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL, timeout=5,
                                       env={**os.environ, "LC_ALL": "C"}).strip()
    except Exception:
        return ""


def _sysfs(path: Path) -> str:
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return ""


def _arm_core_model(cpu: Path) -> str:
    # MIDR identifies the core. Match the implementer and part number,
    # ignoring variant and revision.
    try:
        midr = int(_sysfs(cpu / "regs/identification/midr_el1"), 16)
    except ValueError:
        return ""
    if midr >> 24 != 0x41:
        return ""
    return {0xD85: "ARM Cortex-X925", 0xD87: "ARM Cortex-A725"}.get((midr >> 4) & 0xFFF, "")


def _linux_caches(cpu: Path) -> dict[int, int]:
    caches = {}
    for index in (cpu / "cache").glob("index*"):
        if _sysfs(index / "type") not in ("Data", "Unified"):
            continue
        level = _sysfs(index / "level")
        size = re.fullmatch(r"(\d+)([KMG]?)", _sysfs(index / "size"))
        if level in ("1", "2", "3") and size:
            caches[int(level)] = int(size[1]) * {"": 1, "K": 1024, "M": 1024**2, "G": 1024**3}[size[2]]
    return caches


def _model_name(value: object) -> str:
    name = value.strip() if isinstance(value, str) else ""
    return "" if name == "-" else name


def _clock_mhz(value: object) -> float | None:
    # Missing or non-numeric frequencies must not discard the CPU name.
    try:
        return round(float(value), 1)
    except (TypeError, ValueError):
        return None


def _lscpu(pin_cpu: int | None) -> tuple[str, float | None]:
    if pin_cpu is not None:
        # Prefer a per-CPU fallback when the MIDR is unknown or unavailable.
        text = _run_text(["lscpu", "-J", "-e=CPU,MODELNAME,MAXMHZ"])
        try:
            for row in json.loads(text)["cpus"]:
                if int(row["cpu"]) == pin_cpu:
                    model = _model_name(row.get("modelname"))
                    if model:
                        return model, _clock_mhz(row.get("maxmhz"))
                    break
        except (KeyError, TypeError, ValueError):
            pass
    # Older lscpu versions lack MODELNAME. A summary can list multiple
    # models and clock limits, so only use unambiguous values for a pin.
    try:
        rows = json.loads(_run_text(["lscpu", "-J"]))["lscpu"]
        entries = {}
        for row in rows:
            name = str(row["field"]).rstrip(":").lower()
            if pin_cpu is not None and name in entries and entries[name] != row["data"]:
                entries[name] = None
            else:
                entries[name] = row["data"]
        return _model_name(entries.get("model name")), _clock_mhz(entries.get("cpu max mhz"))
    except (KeyError, TypeError, ValueError):
        return "", None


def detect_hardware(platform_slug_override: str | None = None, cpu_name_override: str | None = None,
                    *, pin_cpu: int | None = None) -> dict:
    """Collect public-safe hardware metadata (zero hostnames, usernames, serials, or local paths)."""
    sys_name = platform.system()
    machine = platform.machine().lower()
    os_label = "macOS" if sys_name == "Darwin" else sys_name
    if sys_name == "Linux" and "microsoft" in platform.release().lower():
        os_label = "WSL2"

    cpu_model = cpu_name_override or ""
    logical_cpus = os.cpu_count() or 1
    physical_cpus = None
    perf_cores = None
    eff_cores = None
    l1d_bytes = None
    l2_bytes = None
    l3_bytes = None
    max_mhz = None
    page_size = None

    try:
        page_size = os.sysconf("SC_PAGE_SIZE")
    except Exception:
        pass

    if sys_name == "Darwin":
        if not cpu_model:
            cpu_model = _run_text(["sysctl", "-n", "machdep.cpu.brand_string"]) or "Apple Silicon"
        p_phys = _run_text(["sysctl", "-n", "hw.physicalcpu"])
        if p_phys.isdigit():
            physical_cpus = int(p_phys)
        p0 = _run_text(["sysctl", "-n", "hw.perflevel0.physicalcpu"])
        p1 = _run_text(["sysctl", "-n", "hw.perflevel1.physicalcpu"])
        if p0.isdigit():
            perf_cores = int(p0)
        if p1.isdigit():
            eff_cores = int(p1)
        for key, target in (("hw.perflevel0.l1dcachesize", "l1d"), ("hw.l1dcachesize", "l1d"),
                            ("hw.perflevel0.l2cachesize", "l2"), ("hw.l2cachesize", "l2"),
                            ("hw.l3cachesize", "l3")):
            val = _run_text(["sysctl", "-n", key])
            if val.isdigit() and int(val) > 0:
                if target == "l1d" and l1d_bytes is None:
                    l1d_bytes = int(val)
                elif target == "l2" and l2_bytes is None:
                    l2_bytes = int(val)
                elif target == "l3" and l3_bytes is None:
                    l3_bytes = int(val)
        freq = _run_text(["sysctl", "-n", "hw.cpufrequency_max"])
        if freq.isdigit() and int(freq) > 0:
            max_mhz = round(int(freq) / 1_000_000.0, 1)

    elif sys_name == "Linux":
        name, max_mhz = _lscpu(pin_cpu)
        cpu_model = cpu_model or name
        if pin_cpu is not None:
            cpu = LINUX_CPU_ROOT / f"cpu{pin_cpu}"
            if not cpu_name_override and machine in ("aarch64", "arm64"):
                cpu_model = _arm_core_model(cpu) or cpu_model
            caches = _linux_caches(cpu)
            l1d_bytes, l2_bytes, l3_bytes = caches.get(1), caches.get(2), caches.get(3)
            max_khz = _sysfs(cpu / "cpufreq/cpuinfo_max_freq")
            if max_khz.isdigit() and int(max_khz) > 0:
                max_mhz = round(int(max_khz) / 1000, 1)
        if not cpu_model:
            processor = ""
            for line in _sysfs(Path("/proc/cpuinfo")).splitlines():
                field, _, value = line.partition(":")
                if field.strip().lower() == "processor":
                    processor = value.strip()
                elif field.strip().lower() == "model name" and (pin_cpu is None or processor == str(pin_cpu)):
                    cpu_model = _model_name(value)
                    if cpu_model:
                        break

    elif sys_name == "Windows":
        if not cpu_model:
            ps = _run_text(["powershell", "-NoProfile", "-Command",
                            "(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name)"])
            cpu_model = ps or platform.processor() or "Windows CPU"

    if not cpu_model:
        cpu_model = platform.processor() or f"{os_label}-{machine}"

    slug = platform_slug_override or normalize_cpu_slug(cpu_model)
    info = {
        "platform_slug": slug,
        "cpu_model": cpu_model,
        "os": os_label,
        "arch": machine,
        "logical_cpus": logical_cpus,
    }
    if physical_cpus is not None:
        info["physical_cpus"] = physical_cpus
    if perf_cores is not None:
        info["performance_cores"] = perf_cores
    if eff_cores is not None:
        info["efficiency_cores"] = eff_cores
    if l1d_bytes is not None:
        info["l1d_cache_bytes"] = l1d_bytes
    if l2_bytes is not None:
        info["l2_cache_bytes"] = l2_bytes
    if l3_bytes is not None:
        info["l3_cache_bytes"] = l3_bytes
    if max_mhz is not None:
        info["max_clock_mhz"] = max_mhz
    if page_size is not None:
        info["page_size_bytes"] = page_size
    return info


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", help="Normalize a literal CPU model string and print the slug")
    parser.add_argument("--probe-json", action="store_true", help="Probe current host and emit sanitized JSON")
    parser.add_argument("--pin-cpu", type=int, help="Probe this logical CPU on Linux")
    args = parser.parse_args()
    if args.pin_cpu is not None and (args.pin_cpu < 0 or not (LINUX_CPU_ROOT / f"cpu{args.pin_cpu}").is_dir()):
        parser.error("--pin-cpu requires an existing Linux CPU")
    if args.cpu:
        print(normalize_cpu_slug(args.cpu))
    elif args.probe_json:
        print(json.dumps(detect_hardware(pin_cpu=args.pin_cpu), indent=2))
    else:
        print(detect_hardware(pin_cpu=args.pin_cpu)["platform_slug"])


if __name__ == "__main__":
    main()
