#!/usr/bin/env python3
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Validate benchmark submission directories for schema, toolchain/flag provenance, oracle parity, and zero PII."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import sys

from benchmark_paths import MOUNT_ROOT, PROFILE_ROOT, REDACTED
from cache_topology import LINUX_CACHE_SCOPE, WINDOWS_CACHE_SCOPE
from linux_cpu import linux_summary
from memory_info import MAX_MEMORY_BYTES, MAX_MODULES, MEMORY_TYPES, SPEED_RANGE
from raw_measurements import raw_measurements
from windows_cpu import windows_affinity, windows_summary

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "harness/manifest/manifest.json"
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
GH_USER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
RUN_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9_]+)*$")

PRE_ABI3_SHA = "3f1f749b959538c39dbe1c580849f0e8a4fcb695e0a10f430677879331c32840"
PRE_ABI3_COMMIT = "ca03b8ccd5edf35497c3cecf240fe3545202e1de"
LEGACY_COMMIT = "7481eea259da69a99d1c79136a0c17fc491a28fa"
LEGACY_MANIFEST_SHAS = {
    "1bcdaa36333f18030066b1d42563ec35312bfe5fc09238e5c34c66160b34f80f",
}
REQUIRED_RESULT_COLS = {
    "cpu", "os", "fixture", "n", "graph", "bits", "hash", "elements",
    "contract", "tier", "width", "isa", "samples", "queries",
    "ns_per_key", "q1_ns_per_key", "q3_ns_per_key", "min_ns_per_key", "gkeys_per_s",
}

AOT_UNITS = {
    "AOT_C_Shared": "C",
    "AOT_Rust_Inline": "Rust",
    "AOT_CPP_Native_Scalar": "Native",
    "AOT_CPP_Native_Batch": "Native",
    "AOT_CPP_Native_ScalarStore": "ScalarStore",
    "AOT_CPP_Portable_Scalar": "Portable",
    "AOT_CPP_Portable_Batch": "Portable",
}

DRIVER_TIERS = {
    "aot.jsonl": set(AOT_UNITS),
    "online.jsonl": {
        "C_Portable_Scalar", "C_Portable_BatchPrefetch", "RawDog_Scalar_API",
        "RawDog_Emitted_Scalar_Batch", "RawDog_SIMD", "LLVM_MCJIT_Scalar", "LLVM_MCJIT_Batch",
    },
    "extra.jsonl": {"HashKeys", "CompactPilot_C_Prefetch", "CompactPilot_RawDog"},
}

PII_PATTERNS = [
    (re.compile(PROFILE_ROOT + r'(?![\\/]|<user>(?:[\\/"]|$))', re.I), "unsanitized user profile path"),
    (re.compile(MOUNT_ROOT, re.I), "local mount path"),
    (re.compile(r"\b(?:private cpu|preprod|colossus)\b", re.I), "restricted internal identifier"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "email address in data payload"),
]


def scan_text_for_pii(path: Path, errors: list[str]) -> None:
    text = path.read_text(encoding="utf-8", errors="replace")
    # Check strings after decoding JSON escapes, including escaped path
    # separators. Keep the raw scan for malformed files and non-JSON data.
    if path.suffix in (".json", ".jsonl") and "\\" in text:
        decoded = []
        for record in (text.splitlines() if path.suffix == ".jsonl" else [text]):
            try:
                # Retain duplicate names so a later entry cannot hide a path.
                value = json.loads(record, object_pairs_hook=list)
            except ValueError:
                continue
            decoded.append(json.dumps(value, ensure_ascii=False))
        text += "\n" + "\n".join(decoded)
    for regex, reason in PII_PATTERNS:
        if regex.search(text):
            errors.append(f"{path.relative_to(ROOT)}: found {reason}")


def check_dispatch(row: dict, case: dict, where: str) -> None:
    """Match successful vector claims to the native driver's dispatch evidence."""
    tier = row["tier"]
    isa, width = row.get("isa"), row.get("width")
    if tier in AOT_UNITS:
        unit = AOT_UNITS[tier]
        vector = False if unit in ("C", "ScalarStore") else None
        if (width != 1 or isa != ("portable" if unit == "Portable" else "native")
                or row["is_vector"] is not vector):
            raise ValueError(f"{where} invalid AOT dispatch evidence")
    elif tier.startswith("C_Portable_"):
        if (width != 1 or isa != "scalar" or row.get("is_vector") is not False
                or row.get("jit_state") != 0 or row.get("lanes") != 0):
            raise ValueError(f"{where} invalid portable dispatch evidence")
    elif tier == "HashKeys":
        widths = {"Scalar": 1, "NEON": 4, "AVX2": 8, "AVX-512": 16}
        bits = 16 if case["bits"] == 16 and case["elements"] <= 65_536 else 32
        if (isa not in widths or width != widths[isa] or row.get("is_vector") is not (width != 1)
                or row.get("vertex_bits") != bits):
            raise ValueError(f"{where} inconsistent HashKeys dispatch evidence")
    elif tier == "CompactPilot_C_Prefetch":
        if isa != "Scalar" or width != 1 or row.get("is_vector") is not False:
            raise ValueError(f"{where} invalid scalar pilot measurement")
    elif tier == "CompactPilot_RawDog":
        if (isa not in ("AVX2", "AVX-512", "NEON-staging", "SVE2") or width != 16
                or row.get("is_vector") is not (isa != "NEON-staging")):
            raise ValueError(f"{where} invalid pilot dispatch evidence")
    elif tier == "RawDog_SIMD":
        # A wider logical batch can consist of multiple native vectors.
        lanes = {"NEON": 4, "AVX128": 4, "AVX2": 8, "AVX512": 16}
        if (width not in (4, 8, 16) or row.get("jit_state") != 31 or row.get("is_vector") is not True
                or isa not in lanes or row.get("lanes") != lanes[isa] or lanes[isa] > width):
            raise ValueError(f"{where} inconsistent RawDog SIMD dispatch evidence")
    elif tier in ("RawDog_Scalar_API", "RawDog_Emitted_Scalar_Batch"):
        if (isa != "scalar" or width != 1 or row.get("is_vector") is not False
                or row.get("jit_state") != 9 or row.get("lanes") != 0):
            raise ValueError(f"{where} invalid scalar RawDog binding")
    elif tier.startswith("LLVM_MCJIT_"):
        state = row.get("jit_state")
        scalar = tier == "LLVM_MCJIT_Scalar"
        if (type(state) is not int or not state & 1 or state & ~15 or row.get("lanes") != 0
                or (scalar and state & 6) or row.get("is_vector") is not bool(state & 2)
                or isa != ("scalar" if scalar else "LLVM")
                or width not in ((1,) if scalar else (4, 8, 16))):
            raise ValueError(f"{where} invalid LLVM binding")


def validate_raw_measurements(raw_dir: Path, manifest: list[dict], current: bool, lookup_only: bool,
                              units: dict, llvm: bool, arch: str) -> set[str]:
    """Check driver records before normalization can replace fixture fields."""
    by_id = {f["id"]: f for f in manifest}
    by_case = {(f["fixture"], f["graph"], f["bits"], f["hash"]): f for f in manifest}
    sizes = {f["fixture"]: f["n"] for f in manifest}
    sizes.update({"Uniform32_1000000": 1_000_000, "Uniform32_10000000": 10_000_000})
    protocols = set()
    seen = set()
    emitted = set()
    scalar_builds = {}
    for name, where, row in raw_measurements(raw_dir):
        if "windows_samples" in row or "windows_qos" in row:
            protocols.add("windows_cpu")
        if "linux_samples" in row:
            protocols.add("linux_cpu")
        if not (current or "windows_samples" in row or "linux_samples" in row):
            continue

        tier = row.get("tier")
        if tier not in DRIVER_TIERS[name]:
            raise ValueError(f"{where} unexpected measurement tier")
        if current and lookup_only and name != "aot.jsonl" and tier != "CompactPilot_C_Prefetch":
            raise ValueError(f"{where} unexpected measurement in lookup-only capture")
        supported = row.get("status") == "ok"
        if not supported and row.get("status") != "unsupported":
            raise ValueError(f"{where} invalid measurement status")
        if current:
            if type(row.get("width")) is not int:
                raise ValueError(f"{where} invalid measurement width")
            isa = row.get("isa")
            if ((isa in ("NEON", "NEON-staging", "SVE2") and arch not in ("arm64", "aarch64"))
                    or (isa in ("AVX128", "AVX2", "AVX512", "AVX-512") and arch not in ("x86_64", "amd64"))):
                raise ValueError(f"{where} {isa} incompatible with {arch}")
            # Only a driver that compiled code can report its cost.
            compilation = {k for k in row if k.startswith("compile_")}
            expected = set()
            if supported and name == "aot.jsonl":
                expected = {"compile_unit", "compile_unit_us"}
            elif supported and tier.startswith(("RawDog_", "LLVM_MCJIT_")):
                expected = {"compile_warm_us", "compile_cold_us", "compile_samples_us"}
            elif supported and tier == "CompactPilot_RawDog" and compilation:
                expected = {"compile_warm_us", "compile_cold_us"}
            if compilation != expected:
                raise ValueError(f"{where} inconsistent compilation fields")
            for field in compilation - {"compile_unit", "compile_samples_us"}:
                value = row[field]
                if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                    raise ValueError(f"{where} invalid {field}")
            if (("rc" in row) != (not supported and name == "online.jsonl")
                    or ("reason" in row) != (not supported and tier == "CompactPilot_RawDog")):
                raise ValueError(f"{where} inconsistent status fields")
        if not supported:
            if any(k in row for k in ("samples_ns", "windows_samples", "linux_samples", "queries")):
                raise ValueError(f"{where} invalid measurement status")
            if tier == "CompactPilot_RawDog":
                if (row.get("reason") != "PH_E_NOT_IMPLEMENTED" or row.get("width") != 16
                        or row.get("isa") not in ("AVX2", "AVX-512", "NEON-staging", "SVE2")
                        or row.get("is_vector") is not None):
                    raise ValueError(f"{where} invalid unsupported pilot record")
            elif (tier not in ("RawDog_SIMD", "RawDog_Scalar_API", "LLVM_MCJIT_Scalar", "LLVM_MCJIT_Batch")
                  or row.get("rc") != "0xE0040230"  # PH_E_NOT_IMPLEMENTED
                  or row.get("jit_state") != 0 or row.get("lanes") != 0 or row.get("is_vector") is not False
                  or row.get("isa") != ("scalar" if row.get("width") == 1 else "auto")):
                raise ValueError(f"{where} invalid unsupported record")

        if name == "extra.jsonl":
            if "id" in row:
                raise ValueError(f"{where} extra driver does not emit fixture IDs")
            if tier == "HashKeys":
                case = by_case[row["fixture"], row["graph"], row["bits"], row["hash"]]
                if "elements" in row and row["elements"] != case["elements"]:
                    raise ValueError(f"{where} conflicting table size")
                check_dispatch(row, case, where)
                key = (tier, case["id"], row["isa"])
                n = case["n"]
            elif row["hash"] == row["graph"] == "CompactPilot" and row["bits"] == 8:
                if supported:
                    check_dispatch(row, {}, where)
                n = sizes[row["fixture"]]
                key = (tier, row["fixture"], row["isa"])
            else:
                raise ValueError(f"{where} unexpected extra driver identity")
            if row["n"] != n:
                raise ValueError(f"{where} does not match a canonical fixture size")
            passes = (500_000 + n - 1) // n
        else:
            case = by_id[row["id"]]
            identity = ("n", "fixture", "hash", "graph", "bits", "elements")
            if any(row[k] != case[k] for k in identity if k in row):
                raise ValueError(f"{where} measurement does not match fixture")
            if supported:
                check_dispatch(row, case, where)
            if current and name == "aot.jsonl":
                unit = AOT_UNITS[tier]
                if (row.get("compile_unit") != unit or unit not in units
                        or row["compile_unit_us"] != units[unit]["compile_unit_us"]):
                    raise ValueError(f"{where} inconsistent AOT compilation unit")
            if current and supported and tier.startswith(("RawDog_", "LLVM_MCJIT_")):
                builds = row.get("compile_samples_us")
                if (not isinstance(builds, list) or len(builds) != 4
                        or any(type(t) not in (float, int) or not math.isfinite(t) or t < 0 for t in builds)
                        or row.get("compile_cold_us") != builds[0]
                        or row.get("compile_warm_us") != sorted(builds[1:])[1]):
                    raise ValueError(f"{where} inconsistent JIT compilation samples")
                # Both measurements reuse the same scalar compilation.
                if tier in ("RawDog_Scalar_API", "RawDog_Emitted_Scalar_Batch"):
                    if scalar_builds.setdefault(case["id"], builds) != builds:
                        raise ValueError(f"{where} conflicting scalar JIT compilation samples")
            key = (tier, case["id"], row.get("width", 1))
            if tier == "RawDog_Scalar_API" and supported:
                emitted.add(("RawDog_Emitted_Scalar_Batch", case["id"], 1))
            n, passes = case["n"], 8
        if key in seen:
            raise ValueError(f"{where} duplicate measurement {key}")
        seen.add(key)
        if not supported:
            continue
        timings = row.get("samples_ns")
        if (not isinstance(timings, list) or len(timings) != 9 or
                any(type(t) is not int or t <= 0 for t in timings)):
            raise ValueError(f"{where} expected 9 positive timing samples")
        if type(row.get("queries")) is not int or row["queries"] != passes * n:
            raise ValueError(f"{where} expected {passes * n} queries per sample")

    if current:
        # Unsupported JIT combinations still have a record. The emitted
        # scalar batch only runs if scalar compilation succeeded.
        tiers = {tier for tier, unit in AOT_UNITS.items() if unit in units}
        required = {(tier, ident, 1) for tier in tiers for ident in by_id}
        required.update(("CompactPilot_C_Prefetch", fixture, "Scalar") for fixture in sizes)
        if not lookup_only:
            required.update(emitted)
            for ident in by_id:
                required.add(("HashKeys", ident, "Scalar"))
                for tier in ("C_Portable_Scalar", "C_Portable_BatchPrefetch", "RawDog_Scalar_API"):
                    required.add((tier, ident, 1))
                for width in (4, 8, 16):
                    required.add(("RawDog_SIMD", ident, width))
                    if llvm:
                        required.add(("LLVM_MCJIT_Batch", ident, width))
                if llvm:
                    required.add(("LLVM_MCJIT_Scalar", ident, 1))
            # Each enabled ISA runs on both fixture sets except pilot-only SVE2.
            isas = {isa for t, _, isa in seen if t in ("HashKeys", "CompactPilot_RawDog")}
            if "AVX-512" in isas:
                isas.add("AVX2")  # HasAvx(TRUE) also requires AVX2.
            for isa in isas - {"Scalar"}:
                if isa != "SVE2":
                    required.update(("HashKeys", f, "NEON" if isa == "NEON-staging" else isa) for f in by_id)
                required.update(("CompactPilot_RawDog", f, "NEON-staging" if isa == "NEON" else isa) for f in sizes)
        if seen != required:
            raise ValueError(f"missing or unexpected measurements, e.g. {sorted(required ^ seen)[0]}")
    return protocols


def validate_cpu_results(raw_dir: Path, sub: dict, hw: dict, toolchain: dict, rows: list[dict]) -> None:
    """Check the requested policy, observed endpoints and published results together."""
    invocations = toolchain["benchmark_invocations"]
    argv = invocations.get("runner_argv", [])
    if not isinstance(argv, list) or any(not isinstance(arg, str) for arg in argv):
        raise ValueError("runner_argv must be an array of strings")
    if sub.get("schema_version") == 2 and (not argv or not argv[0].strip() or argv[0].startswith("-")):
        raise ValueError("runner_argv must include the benchmark runner")
    flags = argparse.ArgumentParser(add_help=False, exit_on_error=False, allow_abbrev=False)
    flags.add_argument("--pin-cpu")
    flags.add_argument("--aot-cpu", default="native")
    flags.add_argument("--lookup-only", action="store_true")
    flags.add_argument("--no-rust", action="store_true")
    flags.add_argument("--windows-qos", choices=("high", "default"))
    flags.add_argument("--windows-min-mhz", type=int)
    args, _ = flags.parse_known_args(argv)
    current = sub.get("schema_version") == 2
    # Older captures include eight more cases and a different FastRange
    # geometry. Use their original identities only for validating raw rows.
    if sub.get("manifest_sha256") in (PRE_ABI3_SHA, *LEGACY_MANIFEST_SHAS):
        manifest = json.loads(MANIFEST.with_name("historical-identities.json").read_bytes())
    else:
        manifest = json.loads(MANIFEST.read_bytes())
    # An ID is meaningful only within its manifest. This also checks old
    # results that predate raw timing telemetry.
    by_id = {case["id"]: case for case in manifest}
    for row in rows:
        if row["graph"] == "CompactPilot":
            continue
        case = by_id.get(row["id"])
        if case is None or any(row[k] != str(case[k]) for k in
                               ("fixture", "n", "graph", "bits", "hash", "elements")):
            raise ValueError("results.csv case identity does not match the submission manifest")
    units = toolchain["aot_compilations"]
    rust = "Rust" in units
    llvm = "online_llvm_stage_cmd" in invocations
    if current:
        if not sub.get("arch") or hw.get("arch") != sub["arch"]:
            raise ValueError("inconsistent capture architecture")
        if not sub.get("cpu_display") or sub["cpu_display"] != hw.get("cpu_model"):
            raise ValueError("inconsistent CPU model")
        pinned = sub["os"] in ("Linux", "WSL2") and sub["affinity"] != "default"
        prefix = ["taskset", "-c", sub["affinity"]] if pinned else []
        if invocations.get("cpu_pinning_prefix") != prefix:
            raise ValueError("inconsistent CPU pinning prefix")
        stages = {"aot_stage_cmd": 5, "extra_stage_cmd": 3}
        if not args.lookup_only:
            stages["online_rawdog_stage_cmd"] = 5
        if llvm:
            stages["online_llvm_stage_cmd"] = 5
        for key, count in stages.items():
            command = invocations.get(key)
            if (not isinstance(command, list) or len(command) != len(prefix) + count
                    or command[:len(prefix)] != prefix or not all(isinstance(a, str) and a for a in command)):
                raise ValueError(f"inconsistent benchmark driver commands for {key}")
        mode = "lookup" if args.lookup_only else "bench"
        online = ["<fixtures>", "0", str(len(manifest) - 1)]
        aot_args = [a.replace("\\", "/") for a in invocations["aot_stage_cmd"][-4:]]
        if (aot_args != ["-B", "<harness>/aot/run.py", "<fixtures>", "<aot_build>"]
                or invocations["extra_stage_cmd"][-2:] != [mode, "<fixtures>"]
                or ("online_rawdog_stage_cmd" in invocations) == args.lookup_only
                or (not args.lookup_only and invocations["online_rawdog_stage_cmd"][-4:] != online + ["raw"])
                or (llvm and invocations["online_llvm_stage_cmd"][-4:] != online + ["llvm"])):
            raise ValueError("inconsistent benchmark driver commands")
        if ((rust and args.no_rust) or (llvm and args.lookup_only)
                or sub.get("llvm_mcjit_enabled") is not llvm
                or toolchain["compilers_and_tools"].get("llvm_mcjit_enabled") is not llvm):
            raise ValueError("inconsistent optional benchmark configuration")
        build = raw_dir / "aot-build.json"
        if not build.is_file():
            raise ValueError("missing raw/aot-build.json")
        aot = json.loads(build.read_bytes())
        if (not isinstance(aot, dict) or aot.get("units") != units
                or aot.get("arch", "").lower() != sub["arch"] or aot.get("cpu") != args.aot_cpu
                or aot.get("cases") != [f["id"] for f in manifest]
                or set(units) - {"Rust"} != set(AOT_UNITS.values()) - {"Rust"}
                or aot.get("manifest_sha256") != sub["manifest_sha256"]):
            raise ValueError("inconsistent AOT build metadata")
        for unit, metadata in units.items():
            field = {"C": "c_compiler", "Rust": "rust_compiler"}.get(unit, "cxx_compiler")
            compiler = metadata.get("compiler")
            if (not isinstance(compiler, str) or not compiler.strip() or compiler.strip() == REDACTED
                    or compiler != toolchain["compilers_and_tools"].get(field)
                    or (unit in ("Native", "Rust") and compiler != sub.get(field))):
                raise ValueError(f"inconsistent compiler identity for {unit}")
            command = metadata.get("cmd")
            if (not isinstance(command, list) or len(command) < 4 or command[-2] != "-o"
                    or not all(isinstance(arg, str) and arg.strip() for arg in command)):
                raise ValueError(f"missing compiler command for {unit}")
            command = [arg.replace("\\", "/") for arg in command]
            source = {"C": "<harness_aot>/lookup.c", "Rust": "<tmp>/inline.rs"}.get(
                unit, "<harness_aot>/driver.cpp")
            if (source not in command[1:-2] or not metadata.get("file")
                    or command[-1] != f"<aot_build>/{metadata['file']}"
                    or ("-DAOT_PORTABLE" in command) != (unit == "Portable")
                    or ("-DAOT_SCALAR_STORE" in command) != (unit == "ScalarStore")):
                raise ValueError(f"inconsistent compiler command for {unit}")
            if unit == "Rust":
                verbose = metadata.get("verbose")
                if (not isinstance(verbose, str) or not verbose or verbose.splitlines()[0] != compiler
                        or verbose != toolchain["compilers_and_tools"].get("rust_verbose")):
                    raise ValueError("inconsistent verbose Rust compiler identity")
    protocols = validate_raw_measurements(raw_dir, manifest, current, args.lookup_only, units, llvm, sub.get("arch"))
    protocols.update(key for key in ("windows_cpu", "linux_cpu") if key in invocations)
    os_name = sub.get("os")
    # Older Windows runners ignored the Linux-only numeric --pin-cpu and
    # recorded default affinity. Group syntax and applied Windows pins are new.
    windows_pin = os_name == "Windows" and (
        ":" in (args.pin_cpu or "") or sub.get("affinity", "default") != "default"
        or invocations.get("affinity", "default") != "default"
    )
    if args.windows_qos or args.windows_min_mhz is not None or windows_pin:
        protocols.add("windows_cpu")
    if not protocols and not current:
        # Legacy runs predate the summaries. Linux already accepted --pin-cpu.
        return

    expected = {"Linux": "linux_cpu", "WSL2": "linux_cpu", "Windows": "windows_cpu"}.get(os_name)
    if expected is None and os_name != "macOS":
        raise ValueError("unknown measurement platform")
    if protocols != ({expected} if expected else set()) or hw.get("os") != os_name:
        raise ValueError("CPU telemetry does not match the submission platform")
    summary = invocations.get(expected)
    if expected and not isinstance(summary, dict):
        raise ValueError(f"missing or invalid {expected} summary")
    affinity = sub["affinity"]
    if os_name == "macOS" and (affinity != "default" or args.pin_cpu is not None):
        raise ValueError("unsupported macOS affinity")
    if affinity != invocations["affinity"] or any(r["affinity"] != affinity for r in rows):
        raise ValueError("inconsistent CPU affinity labels")
    actual = None
    if expected == "windows_cpu":
        if windows_affinity(args.pin_cpu) != affinity:
            raise ValueError("Windows affinity differs from --pin-cpu")
        actual = windows_summary(raw_dir, affinity, args.windows_qos or "high", args.windows_min_mhz)
    elif expected == "linux_cpu":
        if args.pin_cpu is not None and (not re.fullmatch(r"[0-9]+", args.pin_cpu)
                                         or str(int(args.pin_cpu)) != affinity):
            raise ValueError("Linux affinity differs from --pin-cpu")
        actual = linux_summary(raw_dir, affinity)
    if actual is not None and (actual != summary or actual["rows"] != len(rows)):
        raise ValueError(f"{expected} summary or timing count differs from raw data")

    # Use exactly the runner's fixture mapping, quantiles, rounding and CSV
    # representation. A multiset permits reordered rows and retains duplicates.
    from run_benchmark import RESULT_COLS, assemble_results

    normalized = assemble_results(raw_dir, manifest, sub["cpu_display"], os_name, affinity)
    observed = Counter(tuple(row[key] for key in RESULT_COLS) for row in rows)
    derived = Counter(tuple("" if row[key] is None else str(row[key]) for key in RESULT_COLS)
                      for row in normalized)
    if observed != derived:
        raise ValueError("results.csv benchmark identities, counts or timings differ from raw data")
    if current and sub.get("measured_rows") != len(rows):
        raise ValueError("measured_rows differs from results.csv")


def hardware_object(pairs: list[tuple]) -> dict:
    # Reject shadowed values before a duplicate name can hide private data.
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate hardware field")
    return obj


def validate_hardware(hw: dict, affinity: str) -> None:
    """Accept historical captures and only aggregate RAM and cache fields."""
    slices = ("l3_min_slice_bytes", "l3_max_slice_bytes", "l3_total_bytes")
    limits = {
        "memory_total_bytes": (1, MAX_MEMORY_BYTES),
        "memory_populated_dimms": (1, MAX_MODULES),
        "memory_configured_speed_mts": SPEED_RANGE,
        "memory_rated_speed_mts": SPEED_RANGE,
        **{key: (1, 1 << 40) for key in (*slices, "l1d_cache_bytes", "l2_cache_bytes", "l3_cache_bytes")},
    }
    allowed = {
        "platform_slug", "cpu_model", "os", "arch", "logical_cpus", "physical_cpus",
        "performance_cores", "efficiency_cores", "page_size_bytes", "max_clock_mhz",
        "microarchitecture", "governor", "scaling_max_mhz", "energy_performance_preference",
        "memory_type", "asymmetric_l3", "cache_scope", *limits,
    }
    if hw.keys() - allowed or any(isinstance(value, (list, dict)) for value in hw.values()):
        raise ValueError("unexpected hardware field (only aggregate hardware details are allowed)")
    for key, (low, high) in limits.items():
        if key in hw and (type(hw[key]) is not int or not low <= hw[key] <= high):
            raise ValueError(f"{key} must be an integer in {low}..{high}")
    if "memory_type" in hw and hw["memory_type"] not in MEMORY_TYPES:
        raise ValueError("invalid memory_type")
    if hw.get("memory_rated_speed_mts", SPEED_RANGE[1]) < hw.get("memory_configured_speed_mts", 0):
        raise ValueError("memory_rated_speed_mts below configured speed")

    pinned = affinity != "default"
    if "cache_scope" in hw:
        os_name = hw.get("os")
        scope = {"Windows": WINDOWS_CACHE_SCOPE, "Linux": LINUX_CACHE_SCOPE, "WSL2": LINUX_CACHE_SCOPE}
        if not pinned or os_name not in scope or hw["cache_scope"] != scope[os_name]:
            raise ValueError("invalid cache_scope for platform or affinity")
    if type(hw.get("asymmetric_l3", False)) is not bool:
        raise ValueError("asymmetric_l3 must be a boolean")
    if hw.get("asymmetric_l3"):
        if not all(key in hw for key in slices):
            raise ValueError("asymmetric_l3 requires minimum, maximum and total L3 sizes")
        low, high, total = (hw[key] for key in slices)
        if low >= high or low + high > total:
            raise ValueError("inconsistent asymmetric_l3 slice sizes or total")
        if "l3_cache_bytes" in hw:
            size = hw["l3_cache_bytes"]
            if not (low <= size <= high if pinned else size == total):
                raise ValueError("inconsistent l3_cache_bytes for affinity")
    elif any(key in hw for key in slices):
        raise ValueError("L3 slice sizes require asymmetric_l3")


def validate_run_dir(run_dir: Path, manifest_sha: str, *, data_root: Path | None = None) -> list[str]:
    errors: list[str] = []
    rel = run_dir.relative_to(data_root or ROOT / "data")
    if len(rel.parts) != 3:
        return [f"{run_dir}: expected data/<platform-slug>/<github-username>/<run-id>/"]

    slug, gh_user, run_id = rel.parts
    if not SLUG_RE.match(slug):
        errors.append(f"{run_dir}: invalid platform slug {slug!r} (use lowercase kebab-case, e.g. apple-m4-max)")
    if not GH_USER_RE.match(gh_user):
        errors.append(f"{run_dir}: invalid GitHub username {gh_user!r}")
    if not RUN_ID_RE.match(run_id):
        errors.append(f"{run_dir}: invalid run directory {run_id!r} (expected e.g. 20261217-macos-arm64-7481eea2)")

    sub_path = run_dir / "submission.json"
    hw_path = run_dir / "hardware.json"
    tc_path = run_dir / "toolchain.json"
    csv_path = run_dir / "results.csv"
    for req in (sub_path, hw_path, tc_path, csv_path):
        if not req.is_file():
            errors.append(f"{run_dir}: missing required file {req.name}")

    for f in run_dir.rglob("*"):
        if f.is_file():
            scan_text_for_pii(f, errors)

    if errors:
        return errors

    try:
        sub = json.loads(sub_path.read_text())
        hw = json.loads(hw_path.read_text(), object_pairs_hook=hardware_object)
        tc = json.loads(tc_path.read_text())
    except Exception as exc:
        return [f"{run_dir}: malformed JSON: {exc}"]

    if not all(isinstance(item, dict) for item in (sub, hw, tc)):
        return [f"{run_dir}: submission, hardware and toolchain must be JSON objects"]
    if sub.get("platform_slug") != slug:
        errors.append(f"{sub_path}: platform_slug {sub.get('platform_slug')!r} != directory {slug!r}")
    if sub.get("github_user") != gh_user:
        errors.append(f"{sub_path}: github_user {sub.get('github_user')!r} != directory {gh_user!r}")
    ph_sha = sub.get("perfecthash_commit", "")
    if not isinstance(ph_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", ph_sha):
        errors.append(f"{sub_path}: perfecthash_commit must be an exact 40-char lowercase git SHA (got {ph_sha!r})")
    archived = (sub.get("manifest_sha256") == PRE_ABI3_SHA and ph_sha == PRE_ABI3_COMMIT) or (
        sub.get("schema_version") == 1 and ph_sha == LEGACY_COMMIT
        and sub.get("manifest_sha256") in LEGACY_MANIFEST_SHAS
    )
    if sub.get("manifest_sha256") != manifest_sha and not archived:
        errors.append(f"{sub_path}: manifest_sha256 mismatch ({sub.get('manifest_sha256')} != {manifest_sha})")
    if hw.get("platform_slug") != slug:
        errors.append(f"{hw_path}: platform_slug {hw.get('platform_slug')!r} != directory {slug!r}")

    try:
        validate_hardware(hw, sub.get("affinity", "default"))
    except ValueError as exc:
        errors.append(f"{hw_path}: {exc}")

    # Validate toolchain.json provenance & compilation flag capture
    ph_src_meta = tc.get("perfecthash_source", {})
    if not isinstance(ph_src_meta, dict) or ph_src_meta.get("git_commit") != ph_sha:
        errors.append(f"{tc_path}: perfecthash_source.git_commit != submission.json perfecthash_commit")
    if not tc.get("compilers_and_tools") or not tc.get("cmake_configuration") or not tc.get("benchmark_invocations"):
        errors.append(f"{tc_path}: must record compilers_and_tools, cmake_configuration, and benchmark_invocations")
    cmake = tc.get("cmake_configuration")
    if not isinstance(cmake, dict):
        errors.append(f"{tc_path}: cmake_configuration must be a JSON object")
    else:
        for field in ("c_compiler", "cxx_compiler"):
            if cmake.get(field) is not None and not isinstance(cmake[field], str):
                errors.append(f"{tc_path}: cmake_configuration.{field} must be a string or null")
    if "aot_compilations" not in tc or not isinstance(tc["aot_compilations"], dict):
        errors.append(f"{tc_path}: missing aot_compilations dictionary")

    with csv_path.open(encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        cols = set(reader.fieldnames or [])
        missing = REQUIRED_RESULT_COLS - cols
        if missing:
            errors.append(f"{csv_path}: missing columns {sorted(missing)}")
            return errors
        rows = list(reader)

    version = sub.get("schema_version")
    toolchain_version = tc.get("schema_version")
    if (type(version) is not int or type(toolchain_version) is not int or
            version not in (1, 2) or toolchain_version != version):
        errors.append(f"{run_dir}: unknown or mismatched submission and toolchain schema versions")
    invocations = tc.get("benchmark_invocations")
    if not isinstance(invocations, dict):
        errors.append(f"{tc_path}: benchmark_invocations must be a JSON object")
    else:
        try:
            validate_cpu_results(run_dir / "raw", sub, hw, tc, rows)
        except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError, argparse.ArgumentError) as exc:
            errors.append(f"{run_dir}: {exc}")

    if len(rows) < 24:
        errors.append(f"{csv_path}: too few benchmark rows ({len(rows)}; expected >= 24)")

    for idx, r in enumerate(rows, 2):
        try:
            ns = float(r["ns_per_key"])
            gk = float(r["gkeys_per_s"])
            samples = int(r["samples"])
            queries = int(r["queries"])
            other_times = ("q1_ns_per_key", "q3_ns_per_key", "min_ns_per_key",
                           "compile_unit_us", "compile_cold_us", "compile_warm_us")
            if any(not math.isfinite(float(r[k])) for k in other_times if r.get(k)):
                errors.append(f"{csv_path}:{idx}: non-finite time")
                break
            if not (math.isfinite(ns) and math.isfinite(gk) and ns > 0 and gk > 0
                    and samples >= 5 and queries > 0):
                errors.append(f"{csv_path}:{idx}: non-positive timing or insufficient samples")
                break
        except Exception as exc:
            errors.append(f"{csv_path}:{idx}: numeric parse error: {exc}")
            break

    return errors


def discover_runs(data_root: Path) -> list[Path]:
    return [sub.parent for sub in sorted(data_root.glob("*/*/*/submission.json"))]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path, help="Specific run directories to validate (default: all under data/)")
    parser.add_argument("--allow-empty", action="store_true", help="Succeed when data/ has zero submissions yet")
    args = parser.parse_args()

    manifest_sha = hashlib.sha256(MANIFEST.read_bytes()).hexdigest()
    runs = [p.resolve() for p in args.paths] if args.paths else discover_runs(ROOT / "data")

    if not runs:
        if args.allow_empty:
            print("No submissions under data/ yet (--allow-empty).", file=sys.stderr)
            return
        print("No submissions found under data/<platform-slug>/<github-user>/<run-id>/", file=sys.stderr)
        sys.exit(1)

    all_errors: list[str] = []
    for r in runs:
        all_errors.extend(validate_run_dir(r, manifest_sha))

    if all_errors:
        for e in all_errors:
            print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"Validated {len(runs)} submission(s) cleanly: schema, toolchain flags, git SHA, and privacy all verified.")


if __name__ == "__main__":
    main()
