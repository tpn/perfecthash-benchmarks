#!/usr/bin/env python3
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Run precompiled AOT binaries without building, solving or writing files."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("build", type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    fixtures, build = args.fixtures.resolve(), args.build.resolve()
    metadata = json.loads((build / "build.json").read_text())
    digest = hashlib.sha256((fixtures / "manifest.json").read_bytes()).hexdigest()
    if digest != metadata["manifest_sha256"]:
        raise ValueError("manifest differs from AOT build")
    units = metadata["units"]
    if metadata.get("rust_skip"):
        print("AOT Rust unavailable: " + metadata["rust_skip"], file=sys.stderr)
    for unit in ("Native", "Portable", "ScalarStore"):
        cmd = [str(build / units[unit]["file"]),
               "--verify-only" if args.verify_only else "--bench", str(fixtures)]
        count = dict(Native=3, Portable=2, ScalarStore=1)[unit]
        if unit == "Native":
            cmd.append(str(build / units["C"]["file"]))
            if "Rust" in units:
                cmd.append(str(build / units["Rust"]["file"]))
                count += 1
        result = subprocess.run(cmd, check=True, text=True, stdout=subprocess.PIPE)
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        by_case = {case: set() for case in metadata["cases"]}
        for row in rows:
            by_case[row["id"]].add(row["tier"])
            actual = {"AOT_C_Shared": "C", "AOT_Rust_Inline": "Rust"}.get(row["tier"], unit)
            row["compile_unit"] = actual
            row["compile_unit_us"] = units[actual]["compile_unit_us"]
        if (len(rows) != count * len(by_case) or
                any(len(tiers) != count for tiers in by_case.values())):
            raise RuntimeError("incomplete AOT output for " + unit)
        for row in rows:
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
