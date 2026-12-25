#!/usr/bin/env python3
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Verify the 40 CHM fixtures against their hashes and prepare 5 CompactPilot fixtures."""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

U = C.c_uint32
Q = C.c_uint64
P = C.c_void_p
ref = C.byref

HASHES = [
    "MultiplyShiftR",
    "MultiplyShiftRX",
    "Mulshrolate2RX",
    "Mulshrolate4RX",
    "XorShiftMultiplyRX",
    "MultiplyXorShiftMultiplyRX",
]


class Info(C.Structure):
    _fields_ = [(k, U) for k in "key orig size h mask hm im s1 s2 s3 s4 s5".split()] + [
        (k, Q) for k in ("n", "elements", "down")
    ]


def find_online_library(build: Path) -> Path:
    candidates = [
        build / "lib" / "libPerfectHashOnline.dylib",
        build / "lib" / "libPerfectHashOnline.so",
        build / "bin" / "PerfectHashOnline.dll",
        build / "bin" / "Release" / "PerfectHashOnline.dll",
        build / "Release" / "PerfectHashOnline.dll",
    ]
    for p in candidates:
        if p.is_file():
            return p
    for pat in ("*PerfectHashOnline.dylib", "*PerfectHashOnline.so", "*PerfectHashOnline.dll"):
        found = list(build.rglob(pat))
        if found:
            return found[0]
    raise FileNotFoundError(f"Could not find PerfectHashOnline shared library under {build}")


def find_extra_binary(harness_dir: Path, build: Path) -> Path:
    candidates = [
        harness_dir / "extra" / "extra",
        harness_dir / "extra" / "extra.exe",
        build / "bin" / "extra",
        build / "bin" / "extra.exe",
        build / "bin" / "Release" / "extra.exe",
    ]
    for p in candidates:
        if p.is_file():
            return p
    raise FileNotFoundError("Could not find compiled `extra` fixture/benchmark binary")


def mix(x: int) -> int:
    x ^= x >> 16
    x = (x * 0x7FEB352D) & 0xFFFFFFFF
    x ^= x >> 15
    x = (x * 0x846CA68B) & 0xFFFFFFFF
    return x ^ (x >> 16)


def uniform(n: int) -> bytes:
    return struct.pack(f"<{n}I", *sorted(mix(i ^ 0x9E3779B9) for i in range(1, n + 1)))


def check(rc: int) -> None:
    if rc:
        raise RuntimeError(f"PerfectHashOnline call failed: 0x{rc & 0xFFFFFFFF:08x}")


def solve_one(lib_path: Path, out_dir: Path, ph_repo: Path, expected_entry: dict) -> None:
    lib = C.CDLL(str(lib_path))
    if lib.PhOnlineJitGetHashAbiVersion() != 3:
        raise RuntimeError("requires PerfectHash JIT ABI 3")
    h = expected_entry["h"]
    fast = expected_entry["graph"] == "BipartiteFastRange"
    cid = expected_entry["id"]
    bits = expected_entry["bits"]
    n = expected_entry["n"]
    if expected_entry["fixture"] == "HologramWorld-31016":
        raw = (ph_repo / "keys/HologramWorld-31016.keys").read_bytes()
    else:
        raw = uniform(n)
    keys = (U * n).from_buffer_copy(raw)
    assert len(raw) == 4 * n

    ctx = P()
    tab = P()
    check(lib.PhOnlineJitOpen(ref(ctx)))
    check(lib.PhOnlineJitSetMaxConcurrency(ctx, 1))
    check(lib.PhOnlineJitSetDeterministicRngSeed(ctx, Q(0x2021050819811025), 1))
    flags = 4 + (bits == 32) * 8 + fast * 32

    # Replay the exact pinned seeds from manifest.json so every platform generates
    # bit-for-bit identical tables in 1 attempt.
    seeds = list(expected_entry["seeds"])
    pins = list(seeds)
    if h == 0 and not fast:
        if not (pins[2] & 0xFF):
            pins[2] |= 0x20
        if not (pins[2] & 0xFF00):
            pins[2] |= 0x2000
    seed_count = expected_entry["seed_count"]
    check(lib.PhOnlineJitSetMaxSolveAttempts(ctx, 1))
    check(lib.PhOnlineJitSetCreateSeeds(ctx, (U * 5)(*pins), seed_count))
    check(lib.PhOnlineJitCreateTable32Ex(ctx, h, keys, Q(n), flags, ref(tab)))

    d = Info()
    check(lib.PhOnlineJitGetTableInfo(tab, ref(d)))
    assert d.n == n and d.size * 8 == bits and d.h == h and d.elements == expected_entry["elements"]

    result = (U * n)()
    check(lib.PhOnlineJitIndex32Batch(tab, keys, C.c_size_t(n), result))

    data = P()
    length = C.c_size_t()
    size = U()
    elements = C.c_size_t()
    check(lib.PhOnlineJitGetCudaTableData(tab, ref(data), ref(length), ref(size), ref(elements)))
    table_bytes = C.string_at(data, length.value)

    source = P()
    count = C.c_size_t()
    check(lib.PhOnlineJitGetCudaSourceEx(tab, 3, ref(source), ref(count)))
    hpp_bytes = C.string_at(source, count.value)

    for suffix, buf in (("keys", raw), ("expected", bytes(result)), ("table", table_bytes), ("hpp", hpp_bytes)):
        digest = hashlib.sha256(buf).hexdigest()
        want = expected_entry[f"{suffix}_sha256"]
        if digest != want:
            raise RuntimeError(f"{cid}.{suffix} SHA-256 mismatch: got {digest}, expected {want}")
        (out_dir / f"{cid}.{suffix}").write_bytes(buf)

    lib.PhOnlineJitFreeCudaSource(source)
    lib.PhOnlineJitFreeCudaTableData(data)
    lib.PhOnlineJitReleaseTable(tab)
    lib.PhOnlineJitClose(ctx)


def pilot_fixtures_ready(out_dir: Path) -> bool:
    # extra.c writes each table after its keys. The first three key sets
    # come from CHM, while prepare generates the two larger arrays itself.
    header = struct.Struct("<5Q")
    for name, count in (("c00", 31_016), ("c24", 31_016), ("c36", 100_000),
                        ("p1m", 1_000_000), ("p10m", 10_000_000)):
        keys = out_dir / f"{name}.keys"
        pilot = out_dir / f"{name}.pilot"
        if not keys.is_file() or not pilot.is_file():
            return False
        key_info = keys.stat()
        pilot_info = pilot.stat()
        if (key_info.st_size != 4 * count or pilot_info.st_size < header.size
                or key_info.st_mtime_ns > pilot_info.st_mtime_ns):
            return False
        # LoadPilot reads the header, one byte per bucket and four per
        # remap entry. The native driver still verifies the permutation.
        with pilot.open("rb") as stream:
            n, _, parts, buckets, slots = header.unpack(stream.read(header.size))
        if n != count or not 0 < parts * buckets <= n or not n < parts * slots < 2 * n:
            return False
        if pilot_info.st_size != header.size + parts * buckets + 4 * (parts * slots - n):
            return False
    return True


def main() -> None:
    if len(sys.argv) < 4:
        print("usage: prepare_fixtures.py <perfecthash_repo> <build_dir> <fixtures_out_dir> [case_idx]", file=sys.stderr)
        sys.exit(2)
    ph_repo, build, out_dir = (Path(s).resolve() for s in sys.argv[1:4])
    harness_dir = Path(__file__).resolve().parent
    manifest_src = harness_dir / "manifest" / "manifest.json"
    cases_src = harness_dir / "manifest" / "cases.txt"
    manifest = json.loads(manifest_src.read_text())
    targets = build / "benchmark-targets.txt"
    if targets.is_file():
        _, extra, lib, _ = targets.read_text(encoding="utf-8").splitlines()
        lib_path = Path(lib)
        extra_bin = Path(extra)
    else:
        lib_path = find_online_library(build)
        extra_bin = None

    if len(sys.argv) > 4:
        idx = int(sys.argv[4])
        solve_one(lib_path, out_dir, ph_repo, manifest[idx])
        return

    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(manifest_src, out_dir / "manifest.json")
    shutil.copy2(cases_src, out_dir / "cases.txt")

    # Fast check if already prepared and valid
    all_valid = True
    for entry in manifest:
        cid = entry["id"]
        for suffix in ("keys", "expected", "table", "hpp"):
            p = out_dir / f"{cid}.{suffix}"
            if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != entry[f"{suffix}_sha256"]:
                all_valid = False
                break
        if not all_valid:
            break

    if not all_valid:
        print(f"Generating and verifying {len(manifest)} deterministic CHM fixtures into {out_dir} ...", file=sys.stderr, flush=True)
        for idx, entry in enumerate(manifest):
            subprocess.run([sys.executable, "-B", __file__, str(ph_repo), str(build), str(out_dir), str(idx)],
                           check=True, timeout=30)
    else:
        print(f"All {len(manifest)} CHM fixtures in {out_dir} already verified against SHA-256 manifest.", file=sys.stderr, flush=True)

    if not pilot_fixtures_ready(out_dir):
        extra_bin = extra_bin or find_extra_binary(harness_dir, build)
        print("Preparing 5 deterministic CompactPilot fixtures ...", file=sys.stderr, flush=True)
        env = dict(os.environ)
        lib_dir = str(lib_path.parent)
        env["LD_LIBRARY_PATH"] = lib_dir + os.pathsep + env.get("LD_LIBRARY_PATH", "")
        env["DYLD_LIBRARY_PATH"] = lib_dir + os.pathsep + env.get("DYLD_LIBRARY_PATH", "")
        subprocess.run([str(extra_bin), "prepare", str(out_dir)], check=True, env=env)


if __name__ == "__main__":
    main()
