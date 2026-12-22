#!/usr/bin/env python3
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Build the six-hash AOT suite across macOS, Linux, and Windows (sanitizing local paths)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from benchmark_paths import sanitize_path_str as sanitize_arg  # noqa: E402

HASHES = ("MultiplyShiftR", "MultiplyShiftRX", "Mulshrolate2RX", "Mulshrolate4RX",
          "XorShiftMultiplyRX", "MultiplyXorShiftMultiplyRX")
GRAPHS = ("ClassicPow2", "BipartiteFastRange")


def generate(cases, tmp):
    """Specialize all cases in one compilation per target."""
    cpp, rows, c, rust, ids = [], [], [], [], set()
    for case in cases:
        name, h, bits = case["id"], case["h"], case["bits"]
        if (not re.fullmatch("c[0-9]+", name) or name in ids or
                h not in range(6) or case["hash"] != HASHES[h] or
                bits not in (16, 32) or case["graph"] not in GRAPHS):
            raise ValueError(f"invalid CHM case {case}")
        ids.add(name)
        typ = f"uint{bits}_t"
        fast = GRAPHS.index(case["graph"])
        mask, imask = case["hash_mask"], case["index_mask"]
        n, count = case["n"], case["elements"]
        seeds = case["seeds"]
        if (len(seeds) != 5 or n < 1 or count != (2 * mask if fast else mask + 1)
                or not all(isinstance(v, int) and 0 <= v < 2**32
                           for v in [mask, imask, *seeds])):
            raise ValueError(f"invalid table dimensions or seeds for {name}")
        cpp += [f"#define online_jit_table {name}", f'#include "{name}.hpp"',
                "#undef online_jit_table",
                f"namespace {name} = perfecthash::generated::{name};",
                f"static_assert({name}::number_of_keys == {n});",
                f"static_assert({name}::number_of_table_elements == {count});",
                f"static_assert({name}::hash_mask == {mask}u);",
                f"static_assert({name}::index_mask == {imask}u);",
                f"static_assert({name}::downsize_bitmap == 0);",
                f"static_assert({name}::original_key_size_bytes == 4);",
                f"static_assert(sizeof({name}::table_data_type) == {bits // 8});"]
        for i, seed in enumerate(seeds, 1):
            if i <= (5 if h in (3, 5) else 3):
                cpp.append(f"static_assert({name}::seed{i} == {seed}u);")
        spec = f"<{typ}, {name}::index_from_key>"
        rows.append(f'    {{"{name}",{n},{count},{bits // 8},reduce{spec},batch{spec}}},')
        constants = [imask, h, fast, *seeds, mask]
        c.append(f"DEFINE_LOOKUP({name}, {typ}, " +
                 ", ".join(f"{v}u" for v in constants) + ")")
        rust.append(f"define_lookup!(reduce_{name}, u{bits}, {count}, {imask}, {h}, "
                    + ("true" if fast else "false") + ", "
                    + ", ".join(str(v) for v in [*seeds, mask]) + ");")
    if not rows:
        raise ValueError("no CHM cases to build")
    cpp.extend(["static const Case cases[] = {", *rows, "};"])
    for ext, lines in (("hpp", cpp), ("h", c), ("rs", rust)):
        (tmp / f"cases.{ext}").write_text("\n".join(lines) + "\n")
    shutil.copyfile(ROOT / "inline.rs", tmp / "inline.rs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cpu", default="native", help="CPU target for -mcpu/-march (default: native)")
    parser.add_argument("--no-rust", action="store_true")
    parser.add_argument("--no-build-timings", action="store_true")
    args = parser.parse_args()
    fixtures, out = args.fixtures.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    meta = out / "build.json"
    if meta.exists():
        meta.unlink()
    manifest = (fixtures / "manifest.json").read_bytes()
    cases = [c for c in json.loads(manifest) if c["graph"] in GRAPHS]
    units = {}
    metadata = dict(manifest_sha256=hashlib.sha256(manifest).hexdigest(),
                    cases=[c["id"] for c in cases], units=units, cpu=args.cpu,
                    compile_scope="whole translation unit, all cases, single build",
                    arch=platform.machine())
    os.environ["PATH"] = str(Path.home() / ".cargo" / "bin") + os.pathsep + os.environ.get("PATH", "")
    arm = platform.machine().lower() in ("arm64", "aarch64") or args.cpu not in ("native",) and "cortex" in args.cpu
    native = ("-mcpu=" if arm else "-march=") + args.cpu
    darwin, windows = sys.platform == "darwin", os.name == "nt"
    suffix = ".dylib" if darwin else ".dll" if windows else ".so"
    default_cc = "clang" if (darwin or windows) else "cc"
    default_cxx = "clang++" if (darwin or windows) else "c++"
    cxx = shlex.split(os.environ.get("CXX", default_cxx))
    cc = shlex.split(os.environ.get("CC", default_cc))
    rust = os.environ.get("RUSTC", "rustc")
    bind = ["-dynamiclib"] if darwin else ["-shared"]
    dl = [] if windows or darwin else ["-ldl"]
    pic = [] if windows else ["-fPIC"]

    with tempfile.TemporaryDirectory(dir=out) as td:
        tmp = Path(td)
        os.environ["TMPDIR"] = str(tmp)
        replacements = [
            (str(tmp), "<tmp>"),
            (str(out), "<aot_build>"),
            (str(fixtures), "<fixtures>"),
            (str(ROOT), "<harness_aot>"),
        ]

        def build(unit, compiler, flags, file):
            cmd = [*compiler, *flags, "-o", str(out / file)]
            probe = [*compiler, "--version"]
            if unit == "Rust":
                probe.append("--verbose")
            lines = subprocess.check_output(probe, text=True).splitlines()
            version = lines[0]
            print(f"AOT {unit}: {version}", file=sys.stderr, flush=True)
            start = None if args.no_build_timings else time.perf_counter_ns()
            subprocess.run(cmd, check=True)
            us = None if start is None else (time.perf_counter_ns() - start) / 1000
            clean_cmd = [sanitize_arg(c, replacements) for c in cmd]
            units[unit] = dict(file=file, compiler=sanitize_arg(version, replacements),
                               cmd=clean_cmd, compile_unit_us=us)
            if unit == "Rust":
                # Capture the version under the same PATH used to build.
                units[unit]["verbose"] = "\n".join(sanitize_arg(line, replacements) for line in lines)

        generate(cases, tmp)
        build("C", cc, ["-std=c11", "-O3", native, *pic, *bind, "-I", str(tmp),
                        str(ROOT / "lookup.c")], "liblookup" + suffix)
        for unit, flags in (("Native", [native]), ("Portable", ["-DAOT_PORTABLE"]),
                            ("ScalarStore", [native, "-DAOT_SCALAR_STORE",
                                             "-fno-tree-vectorize", "-fno-slp-vectorize" if darwin or "clang" in cxx[0].lower() else "-fno-tree-slp-vectorize"])):
            exe = "cpp-" + unit.lower() + (".exe" if windows else "")
            try:
                build(unit, cxx, ["-std=c++17", "-O3", *flags, "-I", str(tmp), "-I", str(fixtures),
                                  str(ROOT / "driver.cpp"), *dl], exe)
            except subprocess.CalledProcessError:
                if unit == "ScalarStore":
                    alt = [native, "-DAOT_SCALAR_STORE", "-fno-vectorize", "-fno-slp-vectorize"]
                    build(unit, cxx, ["-std=c++17", "-O3", *alt, "-I", str(tmp), "-I", str(fixtures),
                                      str(ROOT / "driver.cpp"), *dl], exe)
                else:
                    raise
        if not args.no_rust and shutil.which(rust):
            try:
                build("Rust", [rust], ["--crate-name", "ph_aot", "--edition=2021",
                                       "--crate-type=cdylib", "-C", "opt-level=3", "-C",
                                       "target-cpu=" + args.cpu, str(tmp / "inline.rs")],
                      "libinline" + suffix)
            except (subprocess.CalledProcessError, OSError) as err:
                print(f"Rust compiler failed: {err}", file=sys.stderr)
                # Exception text can contain a repr of the entire command,
                # including escaped local paths. Keep details on stderr.
                metadata["rust_skip"] = "compiler failed"
        else:
            metadata["rust_skip"] = "disabled" if args.no_rust else "rustc unavailable"
    meta.write_text(json.dumps(metadata, indent=2) + "\n")


if __name__ == "__main__":
    main()
