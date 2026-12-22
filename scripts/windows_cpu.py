# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Windows measurement policy and validation shared by the runner and submission checks."""
from pathlib import Path
import re

from raw_measurements import raw_measurements


def windows_affinity(pin: str | None) -> str:
    if pin is None:
        return "default"
    match = re.fullmatch(r"(?:([0-9]{1,5}):)?([0-9]{1,2})", pin)
    if not match or int(match[1] or 0) >= 65535 or int(match[2]) >= 64:
        raise ValueError("Windows --pin-cpu expects [GROUP:]CPU with CPU in 0..63")
    return f"{int(match[1] or 0)}:{int(match[2])}"


def windows_summary(raw_dir: Path, affinity: str, qos: str, min_mhz: int | None) -> dict:
    """Check every endpoint, including changes between successive samples or drivers."""
    if qos not in ("default", "high"):
        raise ValueError("invalid Windows QoS")
    if min_mhz is not None and (type(min_mhz) is not int or min_mhz < 1):
        raise ValueError("--windows-min-mhz must be positive")
    cpus = set()
    frequencies = []
    rows = samples = missing = below_max = migrations = transitions = 0
    for _, where, row in raw_measurements(raw_dir):
        if row.get("status") != "ok":
            continue
        rows += 1
        if row.get("windows_qos") != qos:
            raise ValueError(f"{where} missing or unexpected Windows QoS")
        readings = row.get("windows_samples")
        timings = row.get("samples_ns")
        if (not isinstance(timings, list) or not isinstance(readings, list) or
                not readings or len(readings) != len(timings)):
            raise ValueError(f"{where} missing or misaligned Windows samples")
        for pair in readings:
            if (not isinstance(pair, list) or len(pair) != 8 or
                    any(type(x) is not int or x < 0 for x in pair)):
                raise ValueError(f"{where} malformed Windows CPU readings")
            samples += 1
            migrations += pair[:2] != pair[4:6]
            transitions += bool(pair[2] and pair[6] and pair[2] != pair[6])
            for group, cpu, mhz, maximum in (pair[:4], pair[4:]):
                observed = f"{group}:{cpu}"
                if group >= 65535 or cpu >= 64 or affinity not in ("default", observed):
                    raise ValueError(f"{where} unexpected CPU {observed}, requested {affinity}")
                cpus.add(observed)
                if mhz:
                    frequencies.append(mhz)
                    below_max += mhz < maximum
                else:
                    missing += 1
                if min_mhz and mhz < min_mhz:
                    raise ValueError(f"{where} CPU {observed} reported {mhz or 'unknown'} MHz, "
                                     f"required at least {min_mhz} MHz")
    if not samples:
        raise ValueError("missing Windows timing data")
    return {
        "qos": qos,
        "required_min_mhz": min_mhz,
        "rows": rows,
        "samples": samples,
        "observed_cpus": sorted(cpus),
        "min_mhz": min(frequencies, default=None),
        "max_mhz": max(frequencies, default=None),
        "missing_mhz_readings": missing,
        "below_max_readings": below_max,
        "samples_with_cpu_change": migrations,
        "samples_with_mhz_change": transitions,
    }
