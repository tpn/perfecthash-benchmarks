# PerfectHash Benchmarks — Agent Playbook (`AGENTS.md`)

Welcome! This repository collects reproducible, bit-verified CPU lookup and Speed-of-Light (SOL) benchmarks for [`tpn/perfecthash`](https://github.com/tpn/perfecthash) across all 6 curated hash functions (`MultiplyShiftRX`, `MultiplyShiftR`, `XorShiftMultiplyRX`, `Mulshrolate2RX`, `MultiplyXorShiftMultiplyRX`, `Mulshrolate4RX`) and `CompactPilot`.

To keep your context window lean, **only read the single platform guide in `agents/` that matches the machine you are benchmarking**, plus `agents/submission-and-privacy.md` before opening a Pull Request.

---

## 1. Pick Your Host Guide (Read Only What Matches Your System)

Run `uname -s -m` (or `$env:OS` / `$env:PROCESSOR_ARCHITECTURE` on Windows) and open **one** of:

- **macOS on Apple Silicon (`M1` / `M2` / `M3` / `M4` / `M5` — Base, Pro, Max, Ultra)**: [`agents/macos-apple-silicon.md`](agents/macos-apple-silicon.md)
- **Linux on x86_64 (AMD Zen 3/4/5, Ryzen, Threadripper, EPYC; Intel Core / Xeon)**: [`agents/linux-x86_64.md`](agents/linux-x86_64.md)
- **Linux or WSL2 on ARM64 (NVIDIA Grace, DGX Spark GB10, AWS Graviton, Ampere, Raspberry Pi, Jetson)**: [`agents/linux-arm64.md`](agents/linux-arm64.md)
- **Windows 11 on x64 or ARM64 (Core, Ryzen/Threadripper, Snapdragon X, Grace)**: [`agents/windows-x64-arm64.md`](agents/windows-x64-arm64.md)
- **Submission layout, slug naming, privacy checks, & PR workflow (REQUIRED before commit)**: [`agents/submission-and-privacy.md`](agents/submission-and-privacy.md)

---

## 2. End-to-End 5-Step Workflow

### Step 1 — Identify the Contributor's GitHub Username
Determine the user's GitHub handle (`gh api user -q .login`, `git config github.user`, or ask the user if unavailable). Results **must** land under:

```text
data/<normalized-platform-slug>/<github-username>/<YYYYMMDD-os-arch>/
```

### Step 2 — Check / Install Prerequisites
Follow your platform guide in `agents/` to ensure the machine has:
- **Required**: `git`, `python3` (3.10+), `cmake` (3.22+), and a C11/C++17 compiler (`clang`/`clang++` via Xcode CLT on macOS, `gcc`/`g++` or `clang` on Linux, Visual Studio + LLVM `clang` on Windows).
- **Strongly Recommended** *(unlocks faster tiers & full coverage, auto-detected if present)*:
  - `ninja` (fast parallel builds)
  - `rustc` / `cargo` (compiles the `AOT_Rust_Inline` specialized `#[inline]` tier — often the fastest tier on x86 AVX-512 and tied for fastest on Apple Silicon!)
  - `llvm` dev headers/libraries (`brew install llvm` on macOS, `llvm-18-dev` / `llvm-dev` on Ubuntu/Debian) for the `LLVM_MCJIT_*` online comparison tier (`RawDog` online SIMD JIT requires **zero** external dependencies and always runs).

### Step 3 — Quiesce the System & Verify Core / RAM Telemetry
Keep laptops plugged into AC power outside Low Power Mode, wait for CPU load average (`uptime`) to settle near idle, and avoid running heavy compiles, video playback, or parallel agent jobs during the 3–6 minute timing window. Preview hardware and memory detection first with `python3 scripts/normalize_slug.py --probe-json` (adding `--pin-cpu <id>` on Linux or `--pin-cpu <group:cpu>` on Windows). If `memory_configured_speed_mts` is below `memory_rated_speed_mts` (such as `4800` vs `6000` MT/s when a BIOS or CMOS reset left XMP/EXPO disabled), notify the user before publishing a baseline capture. On big.LITTLE ARM systems (`Cortex-X925 + Cortex-A725`), Intel Hybrid P/E desktops, or asymmetric dual-CCD AMD 3D V-Cache (`X3D`) CPUs (`asymmetric_l3: true`, `96 MiB` V-Cache CCD vs `32 MiB` Frequency CCD), confirm `--pin-cpu` targets the intended core or chiplet per the matching file in `agents/`.

### Step 4 — Run the Turnkey Low-Latency Benchmark Suite
From the repository root, run (`--github-user` auto-detects from `gh api user -q .login` if omitted):

```bash
python3 scripts/run_benchmark.py --github-user <contributor-github-username>
```

What `scripts/run_benchmark.py` does automatically:
1. Clones [`tpn/perfecthash`](https://github.com/tpn/perfecthash) into `.cache/perfecthash-src` (gitignored), checks out the pinned benchmark revision, and records the **exact live 40-character `git rev-parse HEAD` commit SHA** (`perfecthash_commit`, plus any applied harness patch SHA-256 and `benchmarks_repo_commit`) in `submission.json`.
2. Generates and **SHA-256 verifies** all 40 deterministic cache-resident low-latency `Chm01` tables (31K and 100K, with only the two solved hashes for HologramWorld FastRange) and 5 `CompactPilot` reference tables against [`harness/manifest/manifest.json`](harness/manifest/manifest.json) — no external third-party SOTA dependencies or multi-GB DRAM sweeps required.
3. Compiles and runs the AOT specialized C++17 (`Native`, `Portable`, `ScalarStore`), C11 DSO, and optional Rust `#[inline]` tiers, the `< 60 µs` Online `RawDog` SIMD JIT (and optional `LLVM` MCJIT) tiers, and direct SIMD `HashKeys` + `CompactPilot` tiers, checking **every single output** against exact per-key reference oracles.
4. Captures **both JSON and CSV** (+ raw per-sample JSONL) into a commit-tagged, non-clobbering directory `data/<platform-slug>/<contributor-github-username>/<YYYYMMDD-os-arch-ph_short8>/`:
   - `submission.json` (provenance, exact 40-char `tpn/perfecthash` git SHA, compiler summary, manifest SHA-256)
   - `toolchain.json` (**complete reproducibility recipe**: exact `c`/`c++`/`rustc`/`llvm`/`cmake`/`ninja` versions, full CMake `-D` flags & target compile command lines, exact AOT compilation flags & commands per tier, and exact benchmark CLI & API flags)
   - `hardware.json` (sanitized CPU, core/P-E topology, pinned L1d/L2/L3 sizes, asymmetric L3 slices, clock MHz, page size, and optional RAM capacity, type, module count and configured/rated MT/s)
   - `results.csv` (normalized medians, `Q1`, `Q3`, `min` `ns/key` & `Gkeys/s`)
   - `raw/{aot,online,extra}.jsonl` & `raw/aot-build.json` (raw 9-sample nanosecond arrays & AOT build timings)
5. Runs `scripts/validate_submission.py` and regenerates `data/leaderboard.{json,csv}`, `data/all_runs.{json,csv}`, and `README.md` via `scripts/rebuild_leaderboard.py`.

> **Logging New Runs When Upstream `tpn/perfecthash` Updates Land**:
> Pass `--perfecthash-ref main --refresh-perfecthash` (or bump `harness/baseline_revision.json`) to benchmark a new commit or release. Because run directories include the 8-char `PerfectHash` commit SHA (`YYYYMMDD-<os>-<arch>-<sha8>`, auto-suffixed `-r2` if re-run with a different compiler on the same commit), new runs accumulate longitudinally without overwriting prior runs, and `README.md` automatically renders a **Longitudinal Revision & Compiler History** table!

Before comparing results, check the memory speeds and the L3 size for the
selected processor in `hardware.json`. If the runner warns that RAM is below
its rating, verify the intended XMP/EXPO setting. Leave unavailable fields
absent. Never attach module identifiers, firmware dumps or raw OS inventory.
See [memory and cache metadata](agents/submission-and-privacy.md#memory-and-cache-metadata).

### Step 5 — Verify Zero PII & Open a Pull Request
Follow [`agents/submission-and-privacy.md`](agents/submission-and-privacy.md):

```bash
python3 scripts/validate_submission.py
python3 scripts/rebuild_leaderboard.py --check
```

Then create a branch (`results/<platform-slug>-<github-username>`), commit `data/` and the updated `README.md`, push to the user's fork (or repo if they have write access), and open a PR against `tpn/perfecthash-benchmarks`!
