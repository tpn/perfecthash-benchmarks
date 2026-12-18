#!/usr/bin/env python3
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Turnkey end-to-end PerfectHash CPU benchmark runner with full toolchain/flag provenance and longitudinal commit logging."""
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
from normalize_slug import detect_hardware  # noqa: E402

BASELINE_CFG = json.loads((ROOT / "harness/baseline_revision.json").read_text())
PERFECTHASH_REPO_URL = BASELINE_CFG["repo_url"]
PERFECTHASH_DEFAULT_REF = BASELINE_CFG["default_ref"]

RESULT_COLS = [
    "id", "cpu", "os", "affinity", "fixture", "n", "graph", "bits", "hash", "elements",
    "contract", "tier", "width", "isa", "lanes", "vertex_bits", "is_vector",
    "samples", "passes_per_sample", "queries",
    "ns_per_key", "q1_ns_per_key", "q3_ns_per_key", "min_ns_per_key", "gkeys_per_s",
    "compile_cold_us", "compile_warm_us", "compile_unit_us", "is_winner",
]


def sanitize_path_str(text: str, replacements: list[tuple[str, str]]) -> str:
    out = str(text)
    for src, dst in sorted(replacements, key=lambda kv: len(kv[0]), reverse=True):
        if src:
            out = out.replace(src, dst)
            out = out.replace(src.replace("\\", "/"), dst)
    out = re.sub(r"(/Users|/home)/[^/\s\"']+", r"\1/<user>", out)
    out = re.sub(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"']+", r"C:/Users/<user>", out)
    out = re.sub(r"/mnt/[A-Za-z0-9._-]+/[^/\s\"']+", "<mnt_workspace>", out)
    return out


def probe_tool_version(cmd: list[str], replacements: list[tuple[str, str]], multiline: bool = False) -> str | None:
    try:
        out = subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT, timeout=5).strip()
        if not out:
            return None
        cleaned = sanitize_path_str(out, replacements)
        return cleaned if multiline else cleaned.splitlines()[0]
    except Exception:
        return None


def quantile(sorted_vals: list[float], q: float) -> float:
    idx = q * (len(sorted_vals) - 1)
    lo = int(idx)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (idx - lo) * (sorted_vals[hi] - sorted_vals[lo])


def detect_github_user() -> str | None:
    if shutil.which("gh"):
        try:
            u = subprocess.check_output(["gh", "api", "user", "-q", ".login"],
                                        text=True, stderr=subprocess.DEVNULL, timeout=5).strip()
            if u:
                return u
        except Exception:
            pass
    try:
        u = subprocess.check_output(["git", "config", "github.user"],
                                    text=True, stderr=subprocess.DEVNULL, timeout=3).strip()
        if u:
            return u
    except Exception:
        pass
    return None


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


def stage_perfecthash_source(
    cache_dir: Path,
    local_repo: Path | None,
    ref: str,
    refresh: bool,
) -> tuple[Path, dict]:
    ph_dir = cache_dir / "perfecthash-src"
    if not (ph_dir / ".git").exists():
        if ph_dir.exists():
            shutil.rmtree(ph_dir)
        src_url = str(local_repo.resolve()) if local_repo else PERFECTHASH_REPO_URL
        print(f"Cloning PerfectHash source into {ph_dir} ...", file=sys.stderr, flush=True)
        subprocess.run(["git", "clone", "--no-checkout", src_url, str(ph_dir)], check=True)
    elif refresh:
        subprocess.run(["git", "-C", str(ph_dir), "fetch", "--tags", "origin"], check=True)

    # Reset any prior overlay/patch before checking out the target ref
    subprocess.run(["git", "-C", str(ph_dir), "reset", "--hard"], check=True, stdout=subprocess.DEVNULL)
    target_ref = f"origin/{ref}" if (refresh and ref == "main") else ref
    chk_ref = subprocess.run(["git", "-C", str(ph_dir), "rev-parse", "--verify", target_ref],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if chk_ref.returncode != 0:
        subprocess.run(["git", "-C", str(ph_dir), "fetch", "--tags", "origin"], check=True)
    subprocess.run(["git", "-C", str(ph_dir), "checkout", "--force", target_ref], check=True)

    live_commit = subprocess.check_output(["git", "-C", str(ph_dir), "rev-parse", "HEAD"], text=True).strip()
    commit_utc = subprocess.check_output(["git", "-C", str(ph_dir), "show", "-s", "--format=%cI", "HEAD"], text=True).strip()
    describe = subprocess.check_output(["git", "-C", str(ph_dir), "describe", "--tags", "--always"], text=True).strip()

    applied_patches: list[dict] = []
    patch = ROOT / "harness/patches/rawdog-6hash-simd.patch"
    if patch.is_file():
        chk = subprocess.run(["git", "-C", str(ph_dir), "apply", "--check", str(patch)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if chk.returncode == 0:
            subprocess.run(["git", "-C", str(ph_dir), "apply", str(patch)], check=True)
            applied_patches.append({
                "file": "harness/patches/rawdog-6hash-simd.patch",
                "sha256": hashlib.sha256(patch.read_bytes()).hexdigest(),
            })

    root_cm = ph_dir / "CMakeLists.txt"
    marker = "include(\"${PH_BENCH_HARNESS_DIR}/drivers.cmake\")"
    txt = root_cm.read_text()
    if marker not in txt:
        root_cm.write_text(txt + f"\nif(DEFINED PH_BENCH_HARNESS_DIR)\n  {marker}\nendif()\n")

    meta = {
        "repo_url": PERFECTHASH_REPO_URL,
        "requested_ref": ref,
        "git_commit": live_commit,
        "git_short_commit": live_commit[:8],
        "git_describe": describe,
        "git_commit_utc": commit_utc,
        "applied_patches": applied_patches,
    }
    return ph_dir, meta


def extract_cmake_compile_samples(build_dir: Path, replacements: list[tuple[str, str]]) -> dict[str, str]:
    cc_json = build_dir / "compile_commands.json"
    if not cc_json.is_file():
        return {}
    samples: dict[str, str] = {}
    wanted = ("Graph.c", "GraphAvx.c", "GraphNeon.c", "ChmOnline01RawDog.c", "online.cpp", "meta.c", "extra.c")
    try:
        entries = json.loads(cc_json.read_text())
        for item in entries:
            fpath = item.get("file", "")
            for w in wanted:
                if fpath.endswith("/" + w) or fpath.endswith("\\" + w):
                    if w not in samples and item.get("command"):
                        samples[w] = sanitize_path_str(item["command"], replacements)
    except Exception:
        pass
    return samples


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


def choose_run_dir(base_user_dir: Path, default_run_id: str, explicit_run_id: str | None, overwrite: bool) -> Path:
    if explicit_run_id:
        return base_user_dir / explicit_run_id
    cand = base_user_dir / default_run_id
    if overwrite or not cand.exists():
        return cand
    suffix = 2
    while (base_user_dir / f"{default_run_id}-r{suffix}").exists():
        suffix += 1
    return base_user_dir / f"{default_run_id}-r{suffix}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--github-user", help="Contributor GitHub username (auto-detected via `gh api user` if omitted)")
    parser.add_argument("--platform-slug", help="Override auto-detected platform slug (e.g. apple-m4-max)")
    parser.add_argument("--cpu-name", help="Override display CPU name")
    parser.add_argument("--pin-cpu", help="Pin execution to a single logical CPU index on Linux (e.g. 2 or 5)")
    parser.add_argument("--perfecthash-repo", type=Path, help="Optional local tpn/perfecthash git clone to speed staging")
    parser.add_argument("--perfecthash-ref", default=PERFECTHASH_DEFAULT_REF,
                        help=f"PerfectHash git commit/branch/tag to benchmark (default: {PERFECTHASH_DEFAULT_REF[:12]}, or pass `main`)")
    parser.add_argument("--refresh-perfecthash", action="store_true",
                        help="Fetch latest commits/tags from origin before checking out --perfecthash-ref")
    parser.add_argument("--aot-cpu", default="native", help="Target flag for AOT -mcpu/-march/target-cpu (default: native)")
    parser.add_argument("--extra-cmake-arg", action="append", default=[],
                        help="Additional -D... argument passed to CMake configure (repeatable)")
    parser.add_argument("--lookup-only", action="store_true", help="Skip JIT/HashKeys solver paths on memory-constrained SBCs")
    parser.add_argument("--no-rust", action="store_true", help="Skip optional Rust #[inline] AOT tier")
    parser.add_argument("--run-id", help="Override run directory name (default: YYYYMMDD-<os>-<arch>-<ph_short8>)")
    parser.add_argument("--overwrite-run", action="store_true", help="Overwrite existing run dir instead of appending -r2")
    args = parser.parse_args()

    gh_user = args.github_user or detect_github_user()
    if not gh_user:
        raise SystemExit("Could not auto-detect GitHub handle via `gh`; please pass `--github-user <handle>`.")
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", gh_user):
        raise SystemExit(f"Invalid --github-user: {gh_user!r}")

    hw = detect_hardware(args.platform_slug, args.cpu_name)
    slug = hw["platform_slug"]
    cache_dir = ROOT / ".cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    harness_dir = ROOT / "harness"
    manifest_path = harness_dir / "manifest" / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()

    write_extra_fixtures_header(harness_dir / "extra", manifest_path)
    ph_src, ph_meta = stage_perfecthash_source(cache_dir, args.perfecthash_repo, args.perfecthash_ref, args.refresh_perfecthash)
    ph_commit = ph_meta["git_commit"]
    ph_short = ph_meta["git_short_commit"]

    try:
        bench_repo_commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        bench_repo_commit = None

    date_tag = datetime.now(timezone.utc).strftime("%Y%m%d")
    os_slug = hw["os"].lower().replace(" ", "")
    arch_slug = hw["arch"].lower()
    default_run_id = f"{date_tag}-{os_slug}-{arch_slug}-{ph_short}"
    run_dir = choose_run_dir(ROOT / "data" / slug / gh_user, default_run_id, args.run_id, args.overwrite_run)

    build_dir = cache_dir / "build-ph"
    fixtures_dir = cache_dir / "fixtures"
    aot_build_dir = cache_dir / "build-aot"

    replacements = [
        (str(aot_build_dir.resolve()), "<aot_build>"),
        (str(fixtures_dir.resolve()), "<fixtures>"),
        (str(build_dir.resolve()), "<ph_build>"),
        (str(ph_src.resolve()), "<ph_src>"),
        (str(harness_dir.resolve()), "<harness>"),
        (str(ROOT.resolve()), "<bench_repo>"),
    ]

    cmake_cmd = [
        "cmake", "-S", str(ph_src), "-B", str(build_dir),
        "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DPERFECTHASH_USE_CUDA=OFF",
        "-DPERFECTHASH_BUILD_EXES=OFF",
        "-DPERFECTHASH_ENABLE_TESTS=OFF",
        "-DPERFECTHASH_ENABLE_INSTALL=OFF",
        "-DPERFECTHASH_STATIC_LLVM=OFF",
        "-DPERFECTHASH_ENABLE_NATIVE_ARCH=OFF",
        f"-DPH_BENCH_HARNESS_DIR={harness_dir}",
        f"-DPython3_EXECUTABLE={sys.executable}",
        *args.extra_cmake_arg,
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
    cmake_build_cmd = ["cmake", "--build", str(build_dir), "--config", "Release", "--parallel", "6", "--target", *targets]
    subprocess.run(cmake_build_cmd, check=True)
    llvm_build_cmd = None
    if llvm_dir:
        llvm_build_cmd = ["cmake", "--build", str(build_dir), "--config", "Release", "--parallel", "4", "--target", "PerfectHashLLVM"]
        subprocess.run(llvm_build_cmd, check=False)

    subprocess.run([sys.executable, "-B", str(harness_dir / "prepare_fixtures.py"),
                    str(ph_src), str(build_dir), str(fixtures_dir)], check=True)

    aot_cmd = [sys.executable, "-B", str(harness_dir / "aot/build.py"),
               str(fixtures_dir), str(aot_build_dir), "--cpu", args.aot_cpu]
    if args.no_rust:
        aot_cmd.append("--no-rust")
    subprocess.run(aot_cmd, check=True)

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

    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    aot_meta = json.loads((aot_build_dir / "build.json").read_text())
    shutil.copy2(aot_build_dir / "build.json", raw_dir / "aot-build.json")

    env = dict(os.environ)
    lib_dir = str((build_dir / "lib").resolve())
    bin_dir = str((build_dir / "bin").resolve())
    env["LD_LIBRARY_PATH"] = lib_dir + os.pathsep + env.get("LD_LIBRARY_PATH", "")
    env["DYLD_LIBRARY_PATH"] = lib_dir + os.pathsep + env.get("DYLD_LIBRARY_PATH", "")
    env["PATH"] = bin_dir + os.pathsep + env.get("PATH", "")

    aot_run_cmd = [*pin_prefix, sys.executable, "-B", str(harness_dir / "aot/run.py"), str(fixtures_dir), str(aot_build_dir)]
    print(f"Running AOT C++17 / C11 / Rust benchmarks (affinity={affinity_label}) ...", file=sys.stderr, flush=True)
    aot_out = subprocess.check_output(aot_run_cmd, text=True, env=env)
    (raw_dir / "aot.jsonl").write_text(aot_out)

    extra_bin = find_binary(build_dir, "extra")
    online_bin = find_binary(build_dir, "online")

    invocations: dict[str, object] = {
        "runner_argv": [sanitize_path_str(a, replacements) for a in sys.argv],
        "cpu_pinning_prefix": pin_prefix,
        "affinity": affinity_label,
        "aot_stage_cmd": [sanitize_path_str(a, replacements) for a in aot_run_cmd],
    }

    has_llvm_lib = any((build_dir / "lib").glob("*PerfectHashLLVM*")) or any((build_dir / "bin").glob("*PerfectHashLLVM*"))
    if not args.lookup_only:
        raw_online_cmd = [*pin_prefix, str(online_bin), str(fixtures_dir), "0", "47", "raw"]
        invocations["online_rawdog_stage_cmd"] = [sanitize_path_str(a, replacements) for a in raw_online_cmd]
        print("Running Online C Portable + RawDog SIMD JIT benchmarks ...", file=sys.stderr, flush=True)
        online_lines = subprocess.check_output(raw_online_cmd, text=True, env=env)
        if has_llvm_lib:
            llvm_online_cmd = [*pin_prefix, str(online_bin), str(fixtures_dir), "0", "47", "llvm"]
            invocations["online_llvm_stage_cmd"] = [sanitize_path_str(a, replacements) for a in llvm_online_cmd]
            print("Running Online LLVM MCJIT benchmarks ...", file=sys.stderr, flush=True)
            llvm_proc = subprocess.run(llvm_online_cmd, text=True, env=env, stdout=subprocess.PIPE)
            if llvm_proc.returncode == 0:
                online_lines += llvm_proc.stdout
        (raw_dir / "online.jsonl").write_text(online_lines)

    extra_mode = "lookup" if args.lookup_only else "bench"
    extra_run_cmd = [*pin_prefix, str(extra_bin), extra_mode, str(fixtures_dir)]
    invocations["extra_stage_cmd"] = [sanitize_path_str(a, replacements) for a in extra_run_cmd]
    print(f"Running SIMD HashKeys + CompactPilot ({extra_mode}) benchmarks ...", file=sys.stderr, flush=True)
    extra_out = subprocess.check_output(extra_run_cmd, text=True, env=env)
    (raw_dir / "extra.jsonl").write_text(extra_out)

    invocations["online_api_parameters"] = {
        "deterministic_rng_seed": "0x2021050819811025",
        "max_concurrency": 1,
        "create_flags_tested": {
            "0x04": "ClassicPow2 16-bit (PH_ONLINE_JIT_CREATE_FLAG_NO_FILE_IO)",
            "0x0C": "ClassicPow2 32-bit (NO_FILE_IO | 32BIT_ASSIGNED)",
            "0x24": "BipartiteFastRange 16-bit (NO_FILE_IO | FASTRANGE/BIPARTITE)",
            "0x2C": "BipartiteFastRange 32-bit (NO_FILE_IO | 32BIT_ASSIGNED | FASTRANGE/BIPARTITE)",
        },
        "compile_flags": "PH_ONLINE_JIT_COMPILE_FLAG_STRICT_VECTOR_WIDTH",
        "vector_widths_tested": [1, 4, 8, 16],
        "timing_protocol": "1 warmup sample + 9 timed samples of 8 full passes per sample (248,128 queries/sample at N=31,016)",
    }

    default_cc = os.environ.get("CC", "clang" if sys.platform == "darwin" else "cc")
    default_cxx = os.environ.get("CXX", "clang++" if sys.platform == "darwin" else "c++")
    rust_bin = os.environ.get("RUSTC", "rustc")
    toolchain = {
        "schema_version": 1,
        "perfecthash_source": ph_meta,
        "benchmarks_repo_commit": bench_repo_commit,
        "compilers_and_tools": {
            "c_compiler": aot_meta.get("units", {}).get("C", {}).get("compiler") or probe_tool_version([default_cc, "--version"], replacements),
            "cxx_compiler": aot_meta.get("units", {}).get("Native", {}).get("compiler") or probe_tool_version([default_cxx, "--version"], replacements),
            "rust_compiler": aot_meta.get("units", {}).get("Rust", {}).get("compiler") or probe_tool_version([rust_bin, "--version"], replacements),
            "rust_verbose": probe_tool_version([rust_bin, "--version", "--verbose"], replacements, multiline=True) if shutil.which(rust_bin) else None,
            "cmake": probe_tool_version(["cmake", "--version"], replacements),
            "ninja": probe_tool_version(["ninja", "--version"], replacements) if shutil.which("ninja") else None,
            "llvm_cmake_dir": sanitize_path_str(llvm_dir, replacements) if llvm_dir else None,
            "llvm_mcjit_enabled": bool(has_llvm_lib),
            "python": f"Python {platform.python_version()} ({platform.python_implementation()})",
        },
        "cmake_configuration": {
            "configure_cmd": [sanitize_path_str(a, replacements) for a in cmake_cmd],
            "build_cmd": [sanitize_path_str(a, replacements) for a in cmake_build_cmd],
            "llvm_build_cmd": [sanitize_path_str(a, replacements) for a in llvm_build_cmd] if llvm_build_cmd else None,
            "sample_target_compile_commands": extract_cmake_compile_samples(build_dir, replacements),
        },
        "aot_compilations": aot_meta.get("units", {}),
        "benchmark_invocations": invocations,
    }
    (run_dir / "toolchain.json").write_text(json.dumps(toolchain, indent=2) + "\n")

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
        "github_user": gh_user,
        "submitted_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "perfecthash_commit": ph_commit,
        "perfecthash_short_commit": ph_short,
        "perfecthash_applied_patches": ph_meta["applied_patches"],
        "benchmarks_repo_commit": bench_repo_commit,
        "manifest_sha256": manifest_sha,
        "cxx_compiler": toolchain["compilers_and_tools"]["cxx_compiler"],
        "rust_compiler": toolchain["compilers_and_tools"]["rust_compiler"],
        "llvm_mcjit_enabled": bool(has_llvm_lib),
        "measured_rows": len(rows),
    }
    (run_dir / "submission.json").write_text(json.dumps(submission, indent=2) + "\n")

    subprocess.run([sys.executable, "-B", str(ROOT / "scripts/validate_submission.py"), str(run_dir)], check=True)
    subprocess.run([sys.executable, "-B", str(ROOT / "scripts/rebuild_leaderboard.py")], check=True)
    print(f"\nBenchmark submission ready at: {run_dir.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
