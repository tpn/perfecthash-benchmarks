#!/usr/bin/env python3
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Turnkey end-to-end PerfectHash CPU benchmark runner, normalizer, validator, and leaderboard updater."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from normalize_slug import detect_hardware, normalize_cpu_slug  # noqa: E402

PERFECTHASH_REPO_URL = "https://github.com/tpn/perfecthash.git"
PERFECTHASH_PINNED_COMMIT = "7481eea259da69a99d1c79136a0c17fc491a28fa"

RESULT_COLS = [
    "id", "cpu", "os", "affinity", "fixture", "n", "graph", "bits", "hash", "elements",
    "contract", "tier", "width", "isa", "lanes", "vertex_bits", "is_vector",
    "samples", "passes_per_sample", "queries",
    "ns_per_key", "q1_ns_per_key", "q3_ns_per_key", "min_ns_per_key", "gkeys_per_s",
    "compile_cold_us", "compile_warm_us", "compile_unit_us", "is_winner",
]


def quantile(sorted_vals: list[float], q: float) -> float:
    idx = q * (len(sorted_vals) - 1)
    lo = int(idx)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (idx - lo) * (sorted_vals[hi] - sorted_vals[lo])


def discover_llvm_cmake_dir() -> str | None:
    env_dir = os.environ.get("LLVM_DIR")
    if env_dir and Path(env_dir).is_dir():
        return env_dir
    if sys.platform == "darwin":
        for prefix in ("/opt/homebrew/opt/llvm", "/usr/local/opt/llvm"):
            cand = Path(prefix) / "lib/cmake/llvm"
            if (cand / "LLVMConfig.cmake").is_file():
                return str(cand)
        try:
            brew_p = subprocess.check_output(["brew", "--prefix", "llvm"], text=True, stderr=subprocess.DEVNULL).strip()
            cand = Path(brew_p) / "lib/cmake/llvm"
            if (cand / "LLVMConfig.cmake").is_file():
                return str(cand)
        except Exception:
            pass
    elif sys.platform.startswith("linux"):
        cands = sorted(Path("/usr/lib").glob("llvm-*/lib/cmake/llvm/LLVMConfig.cmake"), reverse=True)
        if not cands:
            cands = sorted(Path("/usr/lib").glob("llvm-*/cmake/LLVMConfig.cmake"), reverse=True)
        if cands:
            return str(cands[0].parent)
    return None


def write_extra_fixtures_header(dest: Path, manifest_path: Path) -> None:
    rows = json.loads(manifest_path.read_text())
    lines = [
        "// SPDX-License-Identifier: Apache-2.0",
        "// Copyright (c) 2026 Trent Nelson",
        "static const FIXTURE Fixtures[] = {",
    ]
    for row in rows:
        seeds = ", ".join(f"{int(x)}u" for x in row["seeds"])
        marker = f"PerfectHashHash{row['hash']}FunctionId"
        lines.append(
            f'    {{ "{row["id"]}", "{row["fixture"]}", "{row["hash"]}", "{row["graph"]}", '
            f'{marker}, {row["n"]}u, {row["bits"]}u, {row["hash_mask"]}u, '
            f'{row["index_mask"]}u, {row["elements"]}u, {{{seeds}}} }},'
        )
    lines.append("};")
    (dest / "fixtures.h").write_text("\n".join(lines) + "\n")


def stage_perfecthash_source(cache_dir: Path, local_repo: Path | None) -> Path:
    ph_dir = cache_dir / "perfecthash-src"
    if not (ph_dir / ".git").exists():
        if ph_dir.exists():
            shutil.rmtree(ph_dir)
        src_url = str(local_repo.resolve()) if local_repo else PERFECTHASH_REPO_URL
        print(f"Cloning PerfectHash source into {ph_dir} ...", file=sys.stderr, flush=True)
        subprocess.run(["git", "clone", "--no-checkout", src_url, str(ph_dir)], check=True)
    subprocess.run(["git", "-C", str(ph_dir), "checkout", "--force", PERFECTHASH_PINNED_COMMIT], check=True)

    patch = ROOT / "harness/patches/rawdog-6hash-simd.patch"
    if patch.is_file():
        chk = subprocess.run(["git", "-C", str(ph_dir), "apply", "--check", str(patch)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if chk.returncode == 0:
            subprocess.run(["git", "-C", str(ph_dir), "apply", str(patch)], check=True)

    # Wire harness/drivers.cmake cleanly if not already appended
    root_cm = ph_dir / "CMakeLists.txt"
    marker = "include(\"${PH_BENCH_HARNESS_DIR}/drivers.cmake\")"
    txt = root_cm.read_text()
    if marker not in txt:
        root_cm.write_text(txt + f"\nif(DEFINED PH_BENCH_HARNESS_DIR)\n  {marker}\nendif()\n")
    return ph_dir


def find_binary(build_dir: Path, name: str) -> Path:
    exe = name + (".exe" if os.name == "nt" else "")
    for cand in (
        build_dir / "bin" / exe,
        build_dir / "bin" / "Release" / exe,
        build_dir / exe,
        build_dir / "Release" / exe,
    ):
        if cand.is_file():
            return cand
    found = list(build_dir.rglob(exe))
    if found:
        return found[0]
    raise FileNotFoundError(f"Unable to locate built `{exe}` under {build_dir}")


def contract_for(tier: str, hash_name: str) -> str:
    if tier == "HashKeys":
        return "vertex_pairs"
    if tier == "AOT_CPP_Shuffled_XOR":
        return "shuffled_embedded_xor"
    if tier in ("AOT_CPP_Native_Scalar", "AOT_CPP_Portable_Scalar", "AOT_Rust_Inline"):
        return "sorted_xor"
    if hash_name == "CompactPilot":
        return "pilot_indices"
    return "sorted_indices"


def assemble_results(
    raw_dir: Path,
    manifest: list[dict],
    cpu_display: str,
    os_label: str,
    affinity: str,
) -> list[dict]:
    by_id = {r["id"]: r for r in manifest}
    by_case = {(r["fixture"], r["graph"], r["bits"], r["hash"]): r for r in manifest}
    parsed: list[dict] = []

    for jsonl_name in ("aot.jsonl", "online.jsonl", "extra.jsonl"):
        p = raw_dir / jsonl_name
        if not p.is_file():
            continue
        for line in p.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("status") != "ok":
                continue
            f = None
            if "id" in row:
                f = by_id[row["id"]]
            elif row.get("hash") != "CompactPilot":
                f = by_case[(row["fixture"], row["graph"], int(row["bits"]), row["hash"])]
            if f:
                for k in ("id", "n", "hash", "fixture", "graph", "bits", "elements"):
                    row[k] = f[k]
            samples_ns = sorted(float(x) for x in row["samples_ns"])
            queries = int(row["queries"])
            n = int(row["n"])
            med = statistics.median(samples_ns) / queries
            ct = contract_for(row["tier"], row["hash"])
            parsed.append({
                "id": row.get("id", ""),
                "cpu": cpu_display,
                "os": os_label,
                "affinity": affinity,
                "fixture": row["fixture"],
                "n": n,
                "graph": row.get("graph", ""),
                "bits": row.get("bits", ""),
                "hash": row["hash"],
                "elements": row.get("elements", ""),
                "contract": ct,
                "tier": row["tier"],
                "width": row.get("width", 1),
                "isa": row.get("isa", "native"),
                "lanes": row.get("lanes", ""),
                "vertex_bits": row.get("vertex_bits", ""),
                "is_vector": row.get("is_vector", ""),
                "samples": len(samples_ns),
                "passes_per_sample": queries // n,
                "queries": queries,
                "ns_per_key": f"{med:.9f}",
                "q1_ns_per_key": f"{quantile(samples_ns, 0.25) / queries:.9f}",
                "q3_ns_per_key": f"{quantile(samples_ns, 0.75) / queries:.9f}",
                "min_ns_per_key": f"{samples_ns[0] / queries:.9f}",
                "gkeys_per_s": f"{1.0 / med:.6f}",
                "compile_cold_us": row.get("compile_cold_us", ""),
                "compile_warm_us": row.get("compile_warm_us", ""),
                "compile_unit_us": row.get("compile_unit_us", ""),
                "_ns_float": med,
            })

    # Mark per-(fixture, graph, bits, hash, contract) winners
    groups: dict[tuple, list[dict]] = {}
    for r in parsed:
        key = (r["fixture"], r["graph"], str(r["bits"]), r["hash"], r["contract"])
        groups.setdefault(key, []).append(r)
    for grp in groups.values():
        best_ns = min(x["_ns_float"] for x in grp)
        for x in grp:
            x["is_winner"] = x["_ns_float"] == best_ns
            x.pop("_ns_float", None)
    return parsed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--github-user", required=True, help="GitHub username for data/<platform-slug>/<github-user>/")
    parser.add_argument("--platform-slug", help="Override auto-detected platform slug (e.g. apple-m4-max)")
    parser.add_argument("--cpu-name", help="Override display CPU name")
    parser.add_argument("--pin-cpu", help="Pin execution to a single logical CPU index on Linux (e.g. 2 or 5)")
    parser.add_argument("--perfecthash-repo", type=Path, help="Optional local tpn/perfecthash git clone to speed staging")
    parser.add_argument("--lookup-only", action="store_true", help="Skip JIT/HashKeys solver paths on memory-constrained SBCs")
    parser.add_argument("--no-rust", action="store_true", help="Skip optional Rust #[inline] AOT tier")
    parser.add_argument("--run-id", help="Override run directory name (default: YYYYMMDD-<os>-<arch>)")
    args = parser.parse_args()

    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", args.github_user):
        raise SystemExit(f"Invalid --github-user: {args.github_user!r}")

    hw = detect_hardware(args.platform_slug, args.cpu_name)
    slug = hw["platform_slug"]
    date_tag = datetime.now(timezone.utc).strftime("%Y%m%d")
    os_slug = hw["os"].lower().replace(" ", "")
    arch_slug = hw["arch"].lower()
    run_id = args.run_id or f"{date_tag}-{os_slug}-{arch_slug}"

    cache_dir = ROOT / ".cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    harness_dir = ROOT / "harness"
    manifest_path = harness_dir / "manifest" / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()

    write_extra_fixtures_header(harness_dir / "extra", manifest_path)
    ph_src = stage_perfecthash_source(cache_dir, args.perfecthash_repo)
    build_dir = cache_dir / "build-ph"
    fixtures_dir = cache_dir / "fixtures"
    aot_build_dir = cache_dir / "build-aot"

    cmake_cmd = [
        "cmake", "-S", str(ph_src), "-B", str(build_dir),
        "-DCMAKE_BUILD_TYPE=Release",
        "-DPERFECTHASH_USE_CUDA=OFF",
        "-DPERFECTHASH_BUILD_EXES=OFF",
        "-DPERFECTHASH_ENABLE_TESTS=OFF",
        "-DPERFECTHASH_ENABLE_INSTALL=OFF",
        "-DPERFECTHASH_STATIC_LLVM=OFF",
        "-DPERFECTHASH_ENABLE_NATIVE_ARCH=OFF",
        f"-DPH_BENCH_HARNESS_DIR={harness_dir}",
        f"-DPython3_EXECUTABLE={sys.executable}",
    ]
    if shutil.which("ninja"):
        cmake_cmd[1:1] = ["-G", "Ninja"]
    llvm_dir = discover_llvm_cmake_dir()
    if llvm_dir:
        print(f"Found LLVM CMake config: {llvm_dir}", file=sys.stderr, flush=True)
        cmake_cmd.append(f"-DLLVM_DIR={llvm_dir}")
    else:
        print("LLVM dev config not found; running RawDog + AOT + HashKeys (LLVM MCJIT tier skipped).", file=sys.stderr, flush=True)

    subprocess.run(cmake_cmd, check=True)
    targets = ["PerfectHashOnline", "extra", "online"]
    subprocess.run(["cmake", "--build", str(build_dir), "--config", "Release", "--parallel", "6", "--target", *targets], check=True)
    if llvm_dir:
        subprocess.run(["cmake", "--build", str(build_dir), "--config", "Release", "--parallel", "4", "--target", "PerfectHashLLVM"], check=False)

    # Prepare & SHA-256 verify deterministic fixtures
    subprocess.run([sys.executable, "-B", str(harness_dir / "prepare_fixtures.py"),
                    str(ph_src), str(build_dir), str(fixtures_dir)], check=True)

    # Build AOT C++17 / C11 / (optional) Rust suite
    aot_cmd = [sys.executable, "-B", str(harness_dir / "aot/build.py"), str(fixtures_dir), str(aot_build_dir)]
    if args.no_rust:
        aot_cmd.append("--no-rust")
    subprocess.run(aot_cmd, check=True)

    # Determine pinning wrapper on Linux
    pin_prefix: list[str] = []
    affinity_label = "default"
    if sys.platform.startswith("linux") and shutil.which("taskset"):
        pin_cpu = args.pin_cpu
        if pin_cpu is None and hasattr(os, "sched_getaffinity"):
            allowed = sorted(os.sched_getaffinity(0))
            pin_cpu = str(allowed[min(2, len(allowed) - 1)])
        if pin_cpu is not None:
            pin_prefix = ["taskset", "-c", str(pin_cpu)]
            affinity_label = str(pin_cpu)

    run_dir = ROOT / "data" / slug / args.github_user / run_id
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(aot_build_dir / "build.json", raw_dir / "aot-build.json")

    env = dict(os.environ)
    lib_dir = str((build_dir / "lib").resolve())
    bin_dir = str((build_dir / "bin").resolve())
    env["LD_LIBRARY_PATH"] = lib_dir + os.pathsep + env.get("LD_LIBRARY_PATH", "")
    env["DYLD_LIBRARY_PATH"] = lib_dir + os.pathsep + env.get("DYLD_LIBRARY_PATH", "")
    env["PATH"] = bin_dir + os.pathsep + env.get("PATH", "")

    print(f"Running AOT C++17 / C11 / Rust benchmarks (affinity={affinity_label}) ...", file=sys.stderr, flush=True)
    aot_out = subprocess.check_output(
        [*pin_prefix, sys.executable, "-B", str(harness_dir / "aot/run.py"), str(fixtures_dir), str(aot_build_dir)],
        text=True, env=env,
    )
    (raw_dir / "aot.jsonl").write_text(aot_out)

    extra_bin = find_binary(build_dir, "extra")
    online_bin = find_binary(build_dir, "online")

    if not args.lookup_only:
        print("Running Online C Portable + RawDog SIMD JIT benchmarks ...", file=sys.stderr, flush=True)
        online_lines = subprocess.check_output(
            [*pin_prefix, str(online_bin), str(fixtures_dir), "0", "47", "raw"],
            text=True, env=env,
        )
        has_llvm_lib = any((build_dir / "lib").glob("*PerfectHashLLVM*")) or any((build_dir / "bin").glob("*PerfectHashLLVM*"))
        if has_llvm_lib:
            print("Running Online LLVM MCJIT benchmarks ...", file=sys.stderr, flush=True)
            llvm_proc = subprocess.run(
                [*pin_prefix, str(online_bin), str(fixtures_dir), "0", "47", "llvm"],
                text=True, env=env, stdout=subprocess.PIPE,
            )
            if llvm_proc.returncode == 0:
                online_lines += llvm_proc.stdout
        (raw_dir / "online.jsonl").write_text(online_lines)

    extra_mode = "lookup" if args.lookup_only else "bench"
    print(f"Running SIMD HashKeys + CompactPilot ({extra_mode}) benchmarks ...", file=sys.stderr, flush=True)
    extra_out = subprocess.check_output(
        [*pin_prefix, str(extra_bin), extra_mode, str(fixtures_dir)],
        text=True, env=env,
    )
    (raw_dir / "extra.jsonl").write_text(extra_out)

    rows = assemble_results(raw_dir, manifest, hw["cpu_model"], hw["os"], affinity_label)
    with (run_dir / "results.csv").open("w", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=RESULT_COLS)
        writer.writeheader()
        writer.writerows(rows)

    (run_dir / "hardware.json").write_text(json.dumps(hw, indent=2) + "\n")
    submission = {
        "schema_version": 1,
        "platform_slug": slug,
        "cpu_display": hw["cpu_model"],
        "os": hw["os"],
        "arch": hw["arch"],
        "affinity": affinity_label,
        "github_user": args.github_user,
        "submitted_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "perfecthash_commit": PERFECTHASH_PINNED_COMMIT,
        "manifest_sha256": manifest_sha,
        "measured_rows": len(rows),
    }
    (run_dir / "submission.json").write_text(json.dumps(submission, indent=2) + "\n")

    subprocess.run([sys.executable, "-B", str(ROOT / "scripts/validate_submission.py"), str(run_dir)], check=True)
    subprocess.run([sys.executable, "-B", str(ROOT / "scripts/rebuild_leaderboard.py")], check=True)
    print(f"\nBenchmark submission ready at: {run_dir.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
