# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Check Linux affinity and summarize cpufreq readings alongside timing samples."""
from pathlib import Path

from raw_measurements import raw_measurements


def read_linux_file(path: Path) -> str:
    """Optional sysfs and procfs attributes can be absent or unreadable."""
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return ""


def linux_summary(raw_dir: Path, affinity: str) -> dict:
    """A missing scaling_cur_freq reading is unknown, including under WSL."""
    cpus = set()
    frequencies = []
    rows = samples = missing = migrations = transitions = 0
    for _, where, row in raw_measurements(raw_dir):
        if row.get("status") != "ok":
            continue
        readings = row.get("linux_samples")
        timings = row.get("samples_ns")
        if (not isinstance(timings, list) or not isinstance(readings, list) or
                not readings or len(readings) != len(timings)):
            raise ValueError(f"{where} missing or misaligned Linux samples")
        rows += 1
        for pair in readings:
            if (not isinstance(pair, list) or len(pair) != 4 or
                    any(type(x) is not int or x < 0 for x in pair)):
                raise ValueError(f"{where} invalid Linux processor or frequency")
            samples += 1
            migrations += pair[0] != pair[2]
            transitions += bool(pair[1] and pair[3] and pair[1] != pair[3])
            for cpu, khz in (pair[:2], pair[2:]):
                if affinity not in ("default", str(cpu)):
                    raise ValueError(f"{where} observed CPU {cpu}, requested {affinity}")
                cpus.add(cpu)
                if khz:
                    frequencies.append(khz)
                else:
                    missing += 1
    if not samples:
        raise ValueError("missing Linux timing data")
    return {
        "frequency_source": "scaling_cur_freq",
        "rows": rows,
        "samples": samples,
        "observed_cpus": sorted(cpus),
        "min_khz": min(frequencies, default=None),
        "max_khz": max(frequencies, default=None),
        "missing_khz_readings": missing,
        "samples_with_cpu_change": migrations,
        "samples_with_khz_change": transitions,
    }
