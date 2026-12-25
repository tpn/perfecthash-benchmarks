#!/usr/bin/env python3
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Recompute latency contrasts from adjacent pairs of nine-sample medians."""

import argparse
import csv
import hashlib
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
median = statistics.median


def require(condition, message):
    if not condition:
        raise ValueError(message)


def percent(before, after):
    return 100 * (after / before - 1)


def contrast(blocks):
    """Each block has the same fixture in ABBA or BAAB order."""
    ab, ba, aa, bb, joint = [], [], [], [], []
    for order, slots in blocks:
        require(order in ("ABBA", "BAAB"), "expected ABBA or BAAB")
        a, b = ([v for label, v in zip(order, slots) if label == side]
                for side in "AB")
        require(len(a) == len(b) == 2 and min(slots) > 0, "invalid times")
        first, second = (0, 1) if order == "ABBA" else (1, 0)
        ab.append(percent(a[first], b[first]))
        ba.append(percent(a[second], b[second]))
        aa.append(percent(*a))
        bb.append(percent(*b))
        joint.append(percent(math.sqrt(a[0] * a[1]), math.sqrt(b[0] * b[1])))
    return {"delta": median(ab + ba), "ab": median(ab), "ba": median(ba),
            "aa": median(aa), "bb": median(bb), "blocks": joint,
            "noise": median(abs(x) for x in aa + bb)}


def compute(records, count):
    cells = defaultdict(dict)
    schedule = {}
    queries = {}
    elapsed = {"A": [], "B": []}
    slow = {"A": 0, "B": 0}
    for row in records:
        case, label = row["case"], row["arm"]
        block, slot = int(row["block"]), int(row["slot"])
        require(0 <= block < 6 and 0 <= slot < 4, "invalid block or slot")
        require((block, slot) not in cells[case], "duplicate case in slot")
        require(schedule.setdefault((block, slot), label) == label,
                "arm changed within a slot")
        samples = [int(v) for v in row["times_ns"].split()]
        q = int(row["queries"])
        require(len(samples) == 9 and min(samples) > 0, "invalid sample array")
        require(q > 0 and queries.setdefault(case, q) == q, "query mismatch")
        require(label in elapsed, "unknown arm")
        middle = median(samples)
        cells[case][block, slot] = middle / q
        elapsed[label].extend(t / q for t in samples)
        slow[label] += sum(t > 2 * middle for t in samples)
    require(count > 0 and len(cells) == count and
            all(len(v) == 24 for v in cells.values()),
            "incomplete fixture set")
    orders = ["".join(schedule[i, j] for j in range(4)) for i in range(6)]
    require(orders.count("ABBA") == orders.count("BAAB") == 3, "unbalanced")
    details = {}
    for case, data in cells.items():
        details[case] = contrast([(o, [data[i, j] for j in range(4)])
                                  for i, o in enumerate(orders)])
    rows = list(details.values())
    stats = {k: median(c[k] for c in rows)
              for k in ("delta", "ab", "ba", "aa", "bb", "noise")}
    blocks = [median(c["blocks"][i] for c in rows) for i in range(6)]
    stats.update(blocks=blocks, over=sum(v > 4 for v in blocks),
                 cases=sum(min(r["ab"], r["ba"]) > 4 for r in rows))
    stats["means"] = {k: statistics.fmean(v) for k, v in elapsed.items()}
    stats["slow"] = slow
    stats["samples_per_arm"] = len(elapsed["A"])
    return stats, details


def load_data(directory):
    with (directory / "targets.csv").open(newline="") as f:
        targets = list(csv.DictReader(f))
    index = {row["test"]: row for row in targets}
    require(len(targets) == len(index) > 0, "duplicate or empty target list")
    groups = defaultdict(list)
    with (directory / "samples.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            groups[row["test"], row["experiment"]].append(row)
    require({k for k, _ in groups} == set(index), "wrong target set")
    results = {}
    for key, rows in sorted(groups.items()):
        results[key] = compute(rows, int(index[key[0]]["count"]))
    for name in index:
        require((name, "matched") in results, "matched comparison required")
        cases = results[name, "matched"][1].keys()
        require(all(result[1].keys() == cases for key, result in results.items()
                    if key[0] == name), "fixture mismatch between experiments")
    counts = {}
    for (name, _), rows in groups.items():
        for row in rows:
            key = (name, row["case"])
            q = int(row["queries"])
            require(counts.setdefault(key, q) == q,
                    "query mismatch between experiments")
    workers = defaultdict(list)
    expected = {(exp, r["block"], r["slot"], r["arm"])
                for (name, exp), rows in groups.items()
                if name == "05" and exp.startswith("worker-") for r in rows}
    with (directory / "worker_slots.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            key = r["experiment"], r["block"], r["slot"], r["arm"]
            require(key in expected, "unknown or repeated worker slot")
            expected.remove(key)
            slot = (float(r["wall_s"]), int(r["voluntary"]), int(r["involuntary"]))
            require(math.isfinite(slot[0]) and slot[0] > 0 and min(slot[1:]) >= 0,
                    "invalid worker slot")
            workers[r["experiment"], r["arm"]].append(slot)
    require(not expected and len(workers) == 6, "missing worker data")
    return index, results, workers


def render(directory):
    targets, results, workers = load_data(directory)
    lines = ["# Paired CPU lookup results", "",
             "Positive percentages mean higher latency. See the [method](README.md) "
             "for the reference builds, order and controls. The screen "
             "reference identifies the original alert. The additional "
             "controls each have their own A and B definitions.", ""]
    for section in ("Matched comparisons", "Additional controls"):
        lines.extend(["## " + section, "",
                      "| Test | CPU | Screen reference | Tier | Experiment | Cases | Archived passes | Paired | AB | BA | AA | BB | Typical repeat change, absolute | Blocks above 4% | Cases above 4% in both orders |",
                      "|---|---|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|"])
        for (name, experiment), (stats, _) in results.items():
            if (experiment == "matched") != section.startswith("Matched"):
                continue
            t = targets[name]
            archived = " / ".join(f"{float(t[k]):+.2f}%" for k in ("pass1", "pass2"))
            values = [name, t["platform"], t["reference"], t["tier"],
                      experiment, t["count"], archived if experiment == "matched" else "—"]
            values.extend(f"{stats[k]:+.2f}%" for k in ("delta", "ab", "ba", "aa", "bb"))
            values.extend([f"{stats['noise']:.2f}%", f"{stats['over']}/6",
                           f"{stats['cases']}/{t['count']}"])
            lines.append("| " + " | ".join(values) + " |")
        lines.append("")
    lines.extend(["## EPYC 9575F scalar timing distributions", "",
                  "Each mean gives every timed sample equal weight in ns/key. "
                  "A slow sample exceeds twice its own nine-sample median. "
                  "All samples enter the mean.", "",
                  "| Test | Experiment | Samples per arm | Mean A | Mean B | Change | Slow A | Slow B |",
                  "|---|---|---:|---:|---:|---:|---:|---:|"])
    for (name, experiment), (stats, _) in results.items():
        if name not in ("03", "05"):
            continue
        if (experiment not in ("matched", "placement", "same-caller") and
                not experiment.startswith("worker")):
            continue
        a, b = (stats["means"][arm] for arm in "AB")
        slow = stats["slow"]
        lines.append(f"| {name} | {experiment} | {stats['samples_per_arm']} | "
                     f"{a:.3f} | {b:.3f} | {percent(a, b):+.2f}% | "
                     f"{slow['A']} | {slow['B']} |")
    lines.append("")
    lines.extend(["## Worker comparison process totals", "",
                  "Medians across 12 launches per arm. Each slot covers both "
                  "scalar tiers, setup, verification and teardown. Switch "
                  "counts cover the child process lifetime.", "",
                  "| Experiment | Arm | Elapsed seconds | Voluntary switches | Involuntary switches |",
                  "|---|---|---:|---:|---:|"])
    for (exp, arm), slots in sorted(workers.items()):
        wall, voluntary, involuntary = map(median, zip(*slots))
        lines.append(f"| {exp} | {arm} | {wall:.3f} | {voluntary:g} | {involuntary:g} |")
    lines.append("")
    for f in ("targets.csv", "samples.csv", "worker_slots.csv"):
        data = (directory / f).read_text(encoding="utf-8").encode("utf-8")
        sha = hashlib.sha256(data).hexdigest()
        lines.append(f"- `{f}` SHA-256 `{sha}`")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--cases", nargs=2, metavar=("TEST", "EXPERIMENT"),
                        help="print per-case statistics as JSON")
    args = parser.parse_args()
    if args.cases:
        _, results, _ = load_data(HERE)
        key = tuple(args.cases)
        if key not in results:
            parser.error("unknown test or experiment")
        print(json.dumps(results[key][1], indent=2, sort_keys=True))
        if not args.check:
            raise SystemExit(0)
    report = render(HERE)
    if args.check:
        saved = (HERE / "summary.md").read_text(encoding="utf-8")
        require(report == saved, "summary mismatch")
        print("Paired controls and summary verified.")
    else:
        print(report, end="")
