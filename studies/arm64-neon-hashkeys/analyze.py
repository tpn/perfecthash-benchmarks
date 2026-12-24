#!/usr/bin/env python3
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Replay the paired ARM64 GraphHashKeys study using only the standard library."""

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from statistics import geometric_mean, median
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
MANIFEST = HERE.parents[1] / "harness/manifest/historical-identities.json"
MANIFEST_SHA256 = "4fbc3f7ba0f4f38bbce1b4f6dfeb5aa11cc2e65b3a094fc077acdd35a949be7b"
HEADER = ("processor,cpu,mode,case,placement,step,side,keys,elapsed_ns,"
          "cpu_before,cpu_after,mhz_before,mhz_after,rawdog").split(",")
CPUS = {"A725": (0, 10), "X925": (5, 15)}
CONTROLS = ("c07", "c19", "c24", "c25", "c31", "c43")


class Sample(NamedTuple):
    ns: float
    before: int
    after: int


def read_manifest():
    data = MANIFEST.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != MANIFEST_SHA256:
        raise ValueError("fixture manifest digest mismatch")
    return {f["id"]: f for f in json.loads(data)}


def plan(fixtures):
    for processor, cpus in CPUS.items():
        for cpu in cpus:
            for mode in ("AB", "AA", "BB"):
                for case in fixtures if mode == "AB" else CONTROLS:
                    yield processor, cpu, mode, case


def read_samples(lines, fixtures):
    """Require every planned cell and side in execution order, including controls."""
    reader = csv.reader(lines, strict=True)
    if next(reader, None) != HEADER:
        raise ValueError("unexpected sample columns")
    cells = {}
    for cell in plan(fixtures):
        processor, cpu, mode, case = cell
        fixture = fixtures[case]
        n = fixture["n"]
        # This capture used ST2 only for 32-bit pairs on the A725. The
        # specialized c24 loop handles both shifts of 16 without emission.
        st2 = processor == "A725" and (fixture["bits"] == 32 or fixture["elements"] > 65536)
        static = case == "c24" or (fixture["hash"] == "MultiplyShiftRX" and not st2)
        queries = ((500_000 + n - 1) // n) * n
        pairs = []
        for placement in range(9):
            samples = []
            for step in range(2):
                side = 1 - step if placement % 2 else step
                prefix = [str(x) for x in (*cell, placement, step, side, queries)]
                row = next(reader, [])
                if len(row) != len(HEADER) or row[:8] != prefix:
                    raise ValueError(f"row {reader.line_num}: expected {prefix}")
                if any(not s.isascii() or not s.isdecimal() or len(s) > 12 or
                       str(int(s)) != s for s in row[8:]):
                    raise ValueError(f"row {reader.line_num}: expected unsigned integers")
                elapsed, first, last, before, after, rawdog = map(int, row[8:])
                if not elapsed or first != cpu or last != cpu:
                    raise ValueError(f"row {reader.line_num}: invalid timing or CPU")
                if not 0 < before <= 10_000 or not 0 < after <= 10_000:
                    raise ValueError(f"row {reader.line_num}: invalid reported MHz")
                if rawdog != int(mode[side] == "B" and not static):
                    raise ValueError(f"row {reader.line_num}: inconsistent generated code flag")
                samples.append(Sample(elapsed / queries, before, after))
            # Put the first named implementation first, even on reversed placements.
            pairs.append(samples[::-1] if placement % 2 else samples)
        cells[cell] = pairs
    if next(reader, None) is not None:
        raise ValueError("unexpected rows after last case")
    return cells


def times(pairs):
    return [median(s.ns for s in side) for side in zip(*pairs)]


def speedup(pairs):
    a, b = times(pairs)
    return a / b


def summarize(cells, fixtures):
    lines = [
        "# Paired measurements on DGX Spark GB10",
        "",
        "The first table uses all 48 cases for AB. AA and BB each use the six control cases.",
        "Faster counts cases where B had the lower median. MHz changes count timed sides",
        "whose two frequency readings differed. All sides contribute to the timings.",
        "",
        "| Processor | CPU | All 48 | Classic 16 | Faster | AA | BB | AB MHz range | AB MHz changes |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    classic_cases = [
        "## ClassicPow2 on 31,016 uniform keys",
        "",
        "Timings are medians in ns/key. Throughput is the reciprocal of the B median.",
        "",
        "| Processor | CPU | c24 A → B | B Gkeys/s | A/B | c25 A → B | B Gkeys/s | A/B |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    fast_cases = [
        "## MultiplyShiftRX with BipartiteFastRange",
        "",
        "Each cell gives the A/B ratio. Values below 1 indicate a slowdown.",
        "",
        "| Processor | CPU | c07 | c19 | c31 | c43 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for processor, cpus in CPUS.items():
        for cpu in cpus:
            ab = {case: cells[processor, cpu, "AB", case] for case in fixtures}
            ratios = {case: speedup(pairs) for case, pairs in ab.items()}
            classic = [ratios[k] for k, f in fixtures.items()
                       if f["bits"] == 16 and f["graph"] == "ClassicPow2"]
            aa, bb = (median(speedup(cells[processor, cpu, m, k]) for k in CONTROLS)
                      for m in ("AA", "BB"))
            samples = [s for pairs in ab.values() for pair in pairs for s in pair]
            mhz = [v for s in samples for v in (s.before, s.after)]
            span = str(min(mhz)) if min(mhz) == max(mhz) else f"{min(mhz)}–{max(mhz)}"
            changes = sum(s.before != s.after for s in samples)
            wins = sum(r > 1 for r in ratios.values())
            lines.append(f"| {processor} | {cpu} | {geometric_mean(ratios.values()):.3f}× "
                         f"| {geometric_mean(classic):.3f}× | {wins}/48 | {aa:.3f}× | {bb:.3f}× "
                         f"| {span} | {changes}/{len(samples)} |")
            row = [processor, str(cpu)]
            for case in ("c24", "c25"):
                a, b = times(ab[case])
                row.extend([f"{a:.5f} → {b:.5f}", f"{1/b:.2f}", f"{a/b:.3f}×"])
            classic_cases.append("| " + " | ".join(row) + " |")
            fast = [f"{ratios[k]:.4f}×" for k in ("c07", "c19", "c31", "c43")]
            fast_cases.append(f"| {processor} | {cpu} | " + " | ".join(fast) + " |")

    lines.extend(["", *classic_cases, "", *fast_cases])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check the saved summary")
    args = parser.parse_args()
    fixtures = read_manifest()
    data = (HERE / "samples.csv").read_bytes().replace(b"\r\n", b"\n")
    cells = read_samples(data.decode("ascii").splitlines(), fixtures)
    report = summarize(cells, fixtures)
    report += f"\nSHA-256 of [samples.csv](samples.csv) with LF endings is `{hashlib.sha256(data).hexdigest()}`.\n"
    if args.check:
        if report != (HERE / "summary.md").read_text(encoding="utf-8"):
            raise SystemExit("summary.md does not match the samples")
        print(f"Verified {len(cells)} paired cases and the saved summary.")
    else:
        sys.stdout.buffer.write(report.encode("utf-8"))


if __name__ == "__main__":
    main()
