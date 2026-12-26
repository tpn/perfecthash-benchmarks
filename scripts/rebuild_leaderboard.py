#!/usr/bin/env python3
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Rebuild data/leaderboard.{csv,json}, data/all_runs.{csv,json}, and README.md tables across longitudinal runs."""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
import re
import sys

from memory_info import MEMORY_TYPES

ROOT = Path(__file__).resolve().parent.parent
MAIN_HASHES = [
    ("MultiplyShiftRX", "MSRX"),
    ("MultiplyShiftR", "MSR"),
    ("XorShiftMultiplyRX", "XSMRX"),
    ("Mulshrolate2RX", "M2RX"),
    ("MultiplyXorShiftMultiplyRX", "MXSMRX"),
    ("Mulshrolate4RX", "M4RX"),
]
ONLINE_JIT_TIERS = {
    "RawDog_SIMD",
    "RawDog_Emitted_Scalar_Batch",
    "RawDog_Scalar_API",
    "LLVM_MCJIT_Batch",
    "LLVM_MCJIT_Scalar",
}

BEGIN_MARKER = "<!-- BEGIN LEADERBOARD -->"
END_MARKER = "<!-- END LEADERBOARD -->"


def short_compiler(raw: str | None) -> str:
    if not raw:
        return "—"
    s = raw.strip()
    m = re.search(r"(Apple clang)\s+version\s+([0-9.]+)", s, re.I)
    if m:
        return f"AppleClang {m.group(2)}"
    m = re.search(r"clang\s+version\s+([0-9.]+)", s, re.I)
    if m:
        return f"Clang {m.group(1)}"
    m = re.search(r"(?:gcc|g\+\+|c\+\+)\s*\([^)]*\)\s*([0-9.]+)", s, re.I)
    if m:
        return f"GCC {m.group(1)}"
    m = re.search(r"rustc\s+([0-9.]+)", s, re.I)
    if m:
        return f"rustc {m.group(1)}"
    return s[:28]


# Fallback for runs without sampled target commands. The kernel entry
# points moved from C to C++ without changing their tier names.
KERNEL_LANGUAGES = {
    "7481eea259da69a99d1c79136a0c17fc491a28fa": "C",
    "ca03b8ccd5edf35497c3cecf240fe3545202e1de": "C",
    "4b9f128ae7c4578dacff03708f8b33682287d42c": "C++",
}


def native_kernel(tc: dict, commit: str, source: str) -> tuple[str | None, str | None]:
    """Identify the native entry point build, independent of AOT lookup and JIT dispatch."""
    cmake = tc.get("cmake_configuration")
    if not isinstance(cmake, dict):
        cmake = {}
    commands = cmake.get("sample_target_compile_commands")
    if not isinstance(commands, dict):
        commands = {}
    language = KERNEL_LANGUAGES.get(commit)
    command = ""
    for suffix, lang in ((".cpp", "C++"), (".c", "C")):
        sample = commands.get(source + suffix)
        if isinstance(sample, str) and sample.strip():
            language, command = lang, sample.strip()
            break
    if not language:
        return None, None

    key = "cxx_compiler" if language == "C++" else "c_compiler"
    identity = cmake.get(key)
    if isinstance(identity, str) and re.fullmatch(
            r"[A-Za-z][A-Za-z0-9_+.-]*(?: [0-9][A-Za-z0-9_.+-]*)?", identity.strip()):
        return language, short_compiler(identity)

    # Some older Windows runs recorded the cl version under the C probe
    # and used the same executable for both languages.
    options = cmake.get("configure_cmd")
    flag = "-DCMAKE_CXX_COMPILER=cl" if language == "C++" else "-DCMAKE_C_COMPILER=cl"
    if not command:
        return language, "MSVC" if isinstance(options, list) and flag in options else None
    driver = command.split(maxsplit=1)[0].replace("\\", "/").rsplit("/", 1)[-1].strip('"')
    if driver.lower() in ("cl", "cl.exe"):
        banner = tc.get("compilers_and_tools", {}).get("cmake_c_compiler")
        c_sample = commands.get("extra.c")
        if isinstance(banner, str) and isinstance(c_sample, str) and c_sample.startswith(driver + " "):
            version = re.search(r"Optimizing Compiler Version ([0-9.]+)", banner)
            if version:
                return language, f"MSVC {version[1]}"
        return language, "MSVC"
    # A generic c++ or cc driver does not establish a vendor or version.
    if driver in ("cc", "c++", "gcc", "g++", "clang", "clang++", "clang-cl"):
        return language, driver
    return language, None


def memory_summary(hw: dict) -> str:
    """Describe the available measurements without implying a missing speed."""
    parts = []
    if total := hw.get("memory_total_bytes"):
        parts.append(f"{round(total / 2**30, 2):g} GiB" if total >= 2**30 else f"{total / 2**20:g} MiB")
    kind = hw.get("memory_type")
    configured = hw.get("memory_configured_speed_mts")
    rated = hw.get("memory_rated_speed_mts")
    if kind in MEMORY_TYPES:
        parts.append(f"{kind}-{configured:d}" if configured else kind)
    elif configured:
        parts.append(f"{configured:d} MT/s")
    if rated and rated != configured:
        parts.append(f"(rated {rated:d})" if configured else f"rated {rated:d} MT/s")
    return " ".join(parts)


def l3_summary(hw: dict, affinity: str) -> str:
    """Distinguish the pinned cache from the full set of unequal L3 slices."""
    if not hw.get("asymmetric_l3"):
        return ""
    low, high, total = (hw[k] / 2**20 for k in
                        ("l3_min_slice_bytes", "l3_max_slice_bytes", "l3_total_bytes"))
    parts = []
    if re.fullmatch(r"(?:[0-9]+:)?[0-9]+", affinity) and hw.get("l3_cache_bytes"):
        parts.append(f"{hw['l3_cache_bytes'] / 2**20:g} MiB on CPU {affinity}")
    parts.append(f"{low:g}–{high:g} MiB per slice ({total:g} MiB total)")
    return " · ".join(parts)


def summarize_run(run_dir: Path) -> dict:
    sub = json.loads((run_dir / "submission.json").read_text())
    hw = json.loads((run_dir / "hardware.json").read_text())
    tc_path = run_dir / "toolchain.json"
    tc = json.loads(tc_path.read_text()) if tc_path.is_file() else {}
    with (run_dir / "results.csv").open(encoding="utf-8", newline="") as fp:
        rows = list(csv.DictReader(fp))

    best_31k: dict[str, tuple[float, dict]] = {}
    jit_31k: dict[str, tuple[float, dict]] = {}
    hk_31k: dict[str, tuple[float, dict]] = {}
    pilot_31k: tuple[float, dict] | None = None

    for r in rows:
        ns = float(r["ns_per_key"])
        tier = r["tier"]
        h = r["hash"]
        fix = r["fixture"]
        if "31016" not in fix:
            continue
        if h == "CompactPilot":
            if pilot_31k is None or ns < pilot_31k[0]:
                pilot_31k = (ns, r)
            continue
        if tier == "HashKeys":
            if h not in hk_31k or ns < hk_31k[h][0]:
                hk_31k[h] = (ns, r)
            continue
        if h not in best_31k or ns < best_31k[h][0]:
            best_31k[h] = (ns, r)
        if tier in ONLINE_JIT_TIERS:
            if h not in jit_31k or ns < jit_31k[h][0]:
                jit_31k[h] = (ns, r)

    if not best_31k:
        raise ValueError(f"{run_dir}: no 31K lookup measurements found")

    overall_h, (overall_ns, overall_row) = min(best_31k.items(), key=lambda kv: kv[1][0])
    jit_best = min(jit_31k.items(), key=lambda kv: kv[1][0]) if jit_31k else None
    hk_best = min(hk_31k.items(), key=lambda kv: kv[1][0]) if hk_31k else None

    warm_us = None
    if jit_best and jit_best[1][1].get("compile_warm_us"):
        try:
            warm_us = float(jit_best[1][1]["compile_warm_us"])
        except ValueError:
            warm_us = None

    compilers = tc.get("compilers_and_tools", {})
    win_tier = overall_row["tier"]
    if win_tier == "AOT_Rust_Inline":
        win_compiler = short_compiler(compilers.get("rust_compiler") or sub.get("rust_compiler"))
    elif win_tier.startswith("AOT_C_"):
        win_compiler = short_compiler(compilers.get("c_compiler"))
    elif win_tier.startswith("AOT_CPP"):
        win_compiler = short_compiler(compilers.get("cxx_compiler") or sub.get("cxx_compiler"))
    elif win_tier.startswith("C_Portable_"):
        # The C++ driver calls into CMake's C implementation of the lookup.
        # Older runs may only name the unrelated AOT compiler.
        cmake = tc.get("cmake_configuration")
        cc = cmake.get("c_compiler") if isinstance(cmake, dict) else None
        win_compiler = short_compiler(cc if isinstance(cc, str) else None)
    elif win_tier.startswith("RawDog"):
        win_compiler = "RawDog JIT"
    elif win_tier.startswith("LLVM"):
        win_compiler = "LLVM MCJIT"
    else:
        win_compiler = short_compiler(compilers.get("c_compiler") or compilers.get("cxx_compiler"))

    ph_commit = sub["perfecthash_commit"]
    hk_isa = hk_best[1][1].get("isa") if hk_best else None
    hk_language = hk_compiler = None
    if hk_best:
        source = {"AVX2": "GraphAvx", "AVX-512": "GraphAvx", "NEON": "GraphNeon",
                  "Scalar": "GraphImpl3"}.get(hk_isa)
        if source:
            hk_language, hk_compiler = native_kernel(tc, ph_commit, source)

    pilot = pilot_31k[1] if pilot_31k else {}
    pilot_language = pilot_compiler = None
    if pilot.get("tier") == "CompactPilot_RawDog":
        pilot_compiler = "RawDog JIT"
    elif pilot.get("tier") == "CompactPilot_C_Prefetch":
        pilot_language, pilot_compiler = native_kernel(tc, ph_commit, "PilotMphf")
    run = {
        "platform_slug": sub["platform_slug"],
        "cpu_model": sub.get("cpu_display") or hw.get("cpu_model") or sub["platform_slug"],
        "os": hw.get("os") or sub.get("os", ""),
        "arch": hw.get("arch") or sub.get("arch", ""),
        "github_user": sub["github_user"],
        "submitted_utc": sub.get("submitted_utc", ""),
        "perfecthash_commit": ph_commit,
        "perfecthash_short_commit": ph_commit[:8],
        "run_id": run_dir.name,
        "rel_path": str(run_dir.relative_to(ROOT)).replace("\\", "/"),
        "winning_compiler": win_compiler,
        "best_ns": overall_ns,
        "best_gkeys_s": 1.0 / overall_ns,
        "best_hash": overall_h,
        "best_tier": win_tier,
        "best_isa": overall_row.get("isa") or "native",
        "jit_best_ns": jit_best[1][0] if jit_best else None,
        "jit_best_hash": jit_best[0] if jit_best else None,
        "jit_best_tier": jit_best[1][1]["tier"] if jit_best else None,
        "jit_warm_us": warm_us,
        "hk_best_ns": hk_best[1][0] if hk_best else None,
        "hk_best_gkeys_s": (1.0 / hk_best[1][0]) if hk_best else None,
        "hk_best_isa": hk_isa,
        "hk_best_language": hk_language,
        "hk_best_compiler": hk_compiler,
        "hashes_best_ns": {h: (best_31k[h][0] if h in best_31k else None) for h, _ in MAIN_HASHES},
        "hashes_jit_ns": {h: (jit_31k[h][0] if h in jit_31k else None) for h, _ in MAIN_HASHES},
        "pilot_31k_ns": pilot_31k[0] if pilot_31k else None,
        "pilot_31k_tier": pilot.get("tier"),
        "pilot_31k_isa": pilot.get("isa"),
        "pilot_31k_language": pilot_language,
        "pilot_31k_compiler": pilot_compiler,
    }
    if memory := memory_summary(hw):
        run["memory_summary"] = memory
    if count := hw.get("memory_populated_dimms"):
        run["memory_populated_dimms"] = count
    if l3 := l3_summary(hw, sub.get("affinity", "default")):
        run["l3_summary"] = l3
    return run


def kernel_label(run: dict, metric: str) -> str:
    isa = run[f"{metric}_isa"] or "—"
    compiler = run[f"{metric}_compiler"] or "unknown"
    if metric == "hk_best":
        # GraphHashKeys_NEON may dispatch a generated inner loop. The
        # captured command establishes the build of the entry point only.
        if isa == "NEON":
            return f"NEON · {compiler} build" if run["hk_best_compiler"] else "NEON · unknown build"
        return f"{isa} · {compiler}"
    if run["pilot_31k_tier"] == "CompactPilot_RawDog":
        return f"{compiler} · {isa}"
    return f"Prefetch · {isa} · {compiler}"


def kernel_cell(run: dict, metric: str, *, throughput: bool = False) -> str:
    ns = run[f"{metric}_ns"]
    if ns is None:
        return "—"
    speed = f" (`{run['hk_best_gkeys_s']:.2f}`)" if throughput else ""
    return f"`{ns:.3f}`{speed}<br>{kernel_label(run, metric)}"


def fmt_ns(val: float | None, bold: bool = False) -> str:
    if val is None:
        return "—"
    s = f"`{val:.3f}`"
    return f"**{s}**" if bold else s


def select_best_per_platform_os(all_runs: list[dict]) -> list[dict]:
    best_by_key: dict[tuple[str, str], dict] = {}
    for r in all_runs:
        key = (r["platform_slug"], r["os"])
        if key not in best_by_key or r["best_ns"] < best_by_key[key]["best_ns"]:
            best_by_key[key] = r
    return sorted(best_by_key.values(), key=lambda e: (e["best_ns"], e["platform_slug"], e["os"]))


def display_cpu(run: dict) -> str:
    """Use the processor name consistently across boards with the same SoC."""
    if run["platform_slug"] == "arm-cortex-a76-bcm2712":
        return "Broadcom BCM2712 (ARM Cortex-A76)"
    return run["cpu_model"]


def render_markdown(leaders: list[dict], all_runs: list[dict]) -> str:
    if not leaders:
        return (
            f"{BEGIN_MARKER}\n"
            "_No benchmark submissions merged yet — point your coding agent at `AGENTS.md` and open a PR to claim the first spot!_\n"
            f"{END_MARKER}"
        )

    lines = [BEGIN_MARKER, ""]
    lines.append("### 1. Fastest 31K Lookup Leaderboard (`128 KiB` Table — Best Validated Run per Platform/OS)")
    lines.append("")
    lines.append("| Rank | CPU / Platform | OS (`Arch`) | Best (`ns/key`) | `Gkeys/s` | Winning Hash · Tier (Lookup Compiler) | Online JIT (`ns/key`) | `HashKeys` (`ns` · `Gk/s`)<br>ISA · Build Compiler | `PerfectHash` SHA | By |")
    lines.append("| :---: | :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: |")

    for idx, e in enumerate(leaders, 1):
        jit_str = "—"
        if e["jit_best_ns"] is not None:
            us_part = f" ({e['jit_warm_us']:.0f} µs)" if e["jit_warm_us"] else ""
            jit_str = f"`{e['jit_best_ns']:.3f}`{us_part}"
        hk_str = kernel_cell(e, "hk_best", throughput=True)
        user = e["github_user"]
        sha8 = e["perfecthash_short_commit"]
        sha_full = e["perfecthash_commit"]
        lines.append(
            f"| {idx} | **[{display_cpu(e)}]({e['rel_path']})** | {e['os']} (`{e['arch']}`) | "
            f"**`{e['best_ns']:.3f}`** | **`{e['best_gkeys_s']:.2f}`** | "
            f"`{e['best_hash']}` · `{e['best_tier']}` ({e['winning_compiler']}) | {jit_str} | {hk_str} | "
            f"[`{sha8}`](https://github.com/tpn/perfecthash/commit/{sha_full}) | "
            f"[@{user}](https://github.com/{user}) |"
        )

    lines.append("")
    lines.append("### 2. All 6 Curated Hash Functions (`31K` Lookup, `ns/key` — Lower Is Faster)")
    lines.append("")
    lines.append("| CPU / Platform (`OS`) | `MSRX` | `MSR` | `XSMRX` | `M2RX` | `MXSMRX` | `M4RX` | `CompactPilot` |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for e in leaders:
        hvals = e["hashes_best_ns"]
        min_v = min(v for v in hvals.values() if v is not None)
        cells = [fmt_ns(hvals[h], bold=(hvals[h] == min_v)) for h, _ in MAIN_HASHES]
        pilot_cell = kernel_cell(e, "pilot_31k")
        lines.append(f"| **{display_cpu(e)}** ({e['os']}) | " + " | ".join(cells) + f" | {pilot_cell} |")

    jit_entries = [e for e in leaders if e["jit_best_ns"] is not None]
    if jit_entries:
        lines.append("")
        lines.append("### 3. Online `< 60 µs` JIT Only (`RawDog` SIMD / `LLVM` MCJIT, `ns/key`)")
        lines.append("")
        lines.append("| CPU / Platform (`OS`) | `MSRX` | `MSR` | `XSMRX` | `M2RX` | `MXSMRX` | `M4RX` | Warm Compile |")
        lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
        for e in sorted(jit_entries, key=lambda x: x["jit_best_ns"]):
            jvals = e["hashes_jit_ns"]
            min_j = min(v for v in jvals.values() if v is not None)
            cells = [fmt_ns(jvals[h], bold=(jvals[h] == min_j)) for h, _ in MAIN_HASHES]
            us_cell = f"`{e['jit_warm_us']:.1f} µs`" if e["jit_warm_us"] else "—"
            lines.append(f"| **{display_cpu(e)}** ({e['os']}) | " + " | ".join(cells) + f" | {us_cell} |")

    # Longitudinal section whenever multiple runs exist for any (platform_slug, os)
    counts_by_key: dict[tuple[str, str], list[dict]] = {}
    for r in all_runs:
        counts_by_key.setdefault((r["platform_slug"], r["os"]), []).append(r)
    multi = {k: v for k, v in counts_by_key.items() if len(v) > 1}
    if multi:
        lines.append("")
        lines.append("### 4. Longitudinal Revision & Compiler History (Platforms with Multiple Runs)")
        lines.append("")
        lines.append("| CPU / Platform (`OS`) | Run Directory | `PerfectHash` SHA | Lookup Compiler | Best Lookup (`ns/key`) | Online JIT (`ns/key`) | `HashKeys` (`ns/key`)<br>ISA · Build Compiler | CompactPilot (`ns/key`) | By |")
        lines.append("| :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |")
        for _, grp in sorted(multi.items()):
            for r in sorted(grp, key=lambda x: (x["run_id"], x["best_ns"])):
                sha8 = r["perfecthash_short_commit"]
                sha_full = r["perfecthash_commit"]
                lines.append(
                    f"| **{display_cpu(r)}** ({r['os']}) | [`{r['run_id']}`]({r['rel_path']}) | "
                    f"[`{sha8}`](https://github.com/tpn/perfecthash/commit/{sha_full}) | {r['winning_compiler']} | "
                    f"`{r['best_ns']:.3f}` | {fmt_ns(r['jit_best_ns'])} | "
                    f"{kernel_cell(r, 'hk_best')} | {kernel_cell(r, 'pilot_31k')} | @{r['github_user']} |"
                )

    lines.append("")
    lines.append(END_MARKER)
    return "\n".join(lines)


def render_csv(cols: list[str], rows: list[dict]) -> str:
    fp = StringIO(newline="")
    writer = csv.DictWriter(fp, fieldnames=cols, extrasaction="ignore")
    writer.writeheader()
    for e in rows:
        row = dict(e)
        for k in ("best_ns", "best_gkeys_s", "jit_best_ns", "jit_warm_us", "hk_best_ns", "hk_best_gkeys_s", "pilot_31k_ns"):
            if row.get(k) is not None:
                row[k] = f"{row[k]:.6f}"
        writer.writerow(row)
    return fp.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify README.md and leaderboard files are up to date")
    args = parser.parse_args()

    run_dirs = sorted(p.parent for p in (ROOT / "data").glob("*/*/*/submission.json"))
    all_runs = [summarize_run(d) for d in run_dirs]
    all_runs.sort(key=lambda e: (e["platform_slug"], e["os"], e["run_id"]))
    leaders = select_best_per_platform_os(all_runs)

    block = render_markdown(leaders, all_runs)
    readme_path = ROOT / "README.md"
    readme_text = readme_path.read_text(encoding="utf-8")
    if BEGIN_MARKER not in readme_text or END_MARKER not in readme_text:
        raise RuntimeError(f"README.md missing {BEGIN_MARKER} / {END_MARKER}")

    before = readme_text.split(BEGIN_MARKER, 1)[0]
    after = readme_text.split(END_MARKER, 1)[1]
    updated_readme = before + block + after

    csv_cols = [
        "platform_slug", "cpu_model", "os", "arch", "github_user", "run_id",
        "perfecthash_commit", "winning_compiler",
        "best_ns", "best_gkeys_s", "best_hash", "best_tier", "best_isa",
        "jit_best_ns", "jit_warm_us", "hk_best_ns", "hk_best_gkeys_s", "pilot_31k_ns",
        "hk_best_isa", "hk_best_language", "hk_best_compiler",
        "pilot_31k_tier", "pilot_31k_isa", "pilot_31k_language", "pilot_31k_compiler",
    ]
    for key in ("memory_summary", "memory_populated_dimms", "l3_summary"):
        if any(key in run for run in all_runs):
            csv_cols.append(key)

    outputs = {readme_path: updated_readme}
    for name, rows in (("leaderboard", leaders), ("all_runs", all_runs)):
        outputs[ROOT / f"data/{name}.json"] = json.dumps(rows, indent=2) + "\n"
        outputs[ROOT / f"data/{name}.csv"] = render_csv(csv_cols, rows)

    if args.check:
        for path, expected in outputs.items():
            if not path.is_file() or path.read_text(encoding="utf-8") != expected.replace("\r\n", "\n"):
                sys.exit(f"ERROR: {path.relative_to(ROOT)} is out of sync. Run `python3 scripts/rebuild_leaderboard.py`.")
        print(f"Leaderboard check passed ({len(leaders)} platform/OS leader(s) across {len(all_runs)} total run(s)).")
        return

    (ROOT / "data").mkdir(exist_ok=True)
    for path, contents in outputs.items():
        path.write_text(contents, encoding="utf-8", newline="")
    print(f"Rebuilt README.md leaderboard ({len(leaders)} platform/OS leader(s), {len(all_runs)} total run(s)).")


if __name__ == "__main__":
    main()
