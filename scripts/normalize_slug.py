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
        return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL, timeout=5).strip()
    except Exception:
        return ""


def detect_hardware(platform_slug_override: str | None = None, cpu_name_override: str | None = None) -> dict:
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
        lscpu_txt = _run_text(["lscpu", "-J"])
        if lscpu_txt:
            try:
                entries = {e["field"].rstrip(":").lower(): e["data"] for e in json.loads(lscpu_txt).get("lscpu", [])}
                if not cpu_model:
                    cpu_model = entries.get("model name", "")
                if "cpu max mhz" in entries:
                    try:
                        max_mhz = round(float(entries["cpu max mhz"]), 1)
                    except ValueError:
                        pass
            except Exception:
                pass
        if not cpu_model and Path("/proc/cpuinfo").is_file():
            for line in Path("/proc/cpuinfo").read_text(errors="ignore").splitlines():
                if line.lower().startswith("model name"):
                    cpu_model = line.split(":", 1)[1].strip()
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
    args = parser.parse_args()
    if args.cpu:
        print(normalize_cpu_slug(args.cpu))
    elif args.probe_json:
        print(json.dumps(detect_hardware(), indent=2))
    else:
        print(detect_hardware()["platform_slug"])


if __name__ == "__main__":
    main()
