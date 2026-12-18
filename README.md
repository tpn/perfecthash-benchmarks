# PerfectHash Benchmarks (`perfecthash-benchmarks`)

Reproducible, bit-verified CPU lookup and Speed-of-Light (SOL) benchmarks + community leaderboard for [**PerfectHash**](https://github.com/tpn/perfecthash) across **Apple Silicon (`M1`–`M5`)**, **x86_64 (`AVX2` / `AVX-512`)**, and **ARM64 (`NEON` / `SVE2`)**.

---

## Point Your Favorite Coding Agent Here (Zero Manual Setup!)

Got a MacBook / Mac Studio (`M1`, `M2`, `M3`, `M4`, `M5` — Air, Pro, Max, or Ultra), a Zen 4/5 or Raptor/Arrow Lake workstation, a Snapdragon X laptop, or an ARM64 server? Paste this single prompt into **Codex, Claude Code, Antigravity, Cursor, or Gemini CLI**:

```text
Clone https://github.com/tpn/perfecthash-benchmarks, read AGENTS.md (and only the matching guide in agents/), install any missing prerequisites, run the PerfectHash low-latency benchmark suite on this machine, validate privacy/schema, and open a PR submitting the results under this machine's authenticated GitHub username (from `gh api user -q .login`, asking the user if `gh` is not logged in).
```

Or run manually from a terminal once `cmake`, a C/C++ compiler, and `python3` (plus optional `ninja`, `rustc`, and `llvm`) are installed (`--github-user` auto-detects via `gh` CLI if omitted):

```bash
git clone https://github.com/tpn/perfecthash-benchmarks.git
cd perfecthash-benchmarks
python3 scripts/run_benchmark.py
```

---

## Why Apple Silicon (`M1` → `M5`) & Modern Wide Cores Are So Interesting Here

An order-preserving `Chm01` perfect hash lookup (`Index(Key) = (Table[v1] + Table[v2]) & Mask`) executes **zero branches**, **two integer multiplies** (four for `M4RX`/`MXSMRX`), **two bit shifts**, and **two 16-bit table loads** (~10.5 fused instructions total):

- On a **2020 Apple M1** (`3.20 GHz` 8-wide Firestorm P-core with **`128 KiB` L1d** and **2 scalar integer multipliers**), the entire `128 KiB` 31,016-key table stays **100% resident in L1d**, hitting **`0.534 ns/key` (`1.87 Billion lookups/sec` on a single core — `76.5%` of 8-wide dispatch Speed-of-Light)** in AOT code and **`0.536 ns/key`** in **`16.4 µs` online `RawDog` NEON SIMD JIT**!
- Newer **`M2` / `M3` / `M4` / `M5` (Base, Pro, Max, Ultra)** chips combine higher clocks (`3.5–4.5+ GHz`), wider `9–10`-wide frontends, and `128–192 KiB` L1d caches — we want to map the entire Apple Silicon & modern x86/ARM64 Speed-of-Light curve!

---

## Live Leaderboard

<!-- BEGIN LEADERBOARD -->

### 1. Fastest 31K Lookup Leaderboard (`128 KiB` Table — Best Validated Run per Platform/OS)

| Rank | CPU / Platform | OS (`Arch`) | Best (`ns/key`) | `Gkeys/s` | Winning Hash · Tier (`Compiler`) | Online JIT (`ns/key`) | SIMD `HashKeys` (`ns` · `Gk/s`) | `PerfectHash` SHA | By |
| :---: | :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: |
| 1 | **[Intel Core i9-14900K](data/intel-core-i9-14900k/tpn/20261217-windows-x86_64-7481eea2)** | Windows (`x86_64`) | **`0.459`** | **`2.18`** | `MultiplyShiftR` · `AOT_CPP_Native_Scalar` (Clang 22.1.3) | `1.128` (85 µs) | `0.286` (`3.50`) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 2 | **[Apple M1](data/apple-m1/tpn/20261217-macos-arm64-7481eea2)** | macOS (`arm64`) | **`0.534`** | **`1.87`** | `MultiplyShiftRX` · `AOT_CPP_Native_Scalar` (AppleClang 17.0.0) | `0.536` (16 µs) | `0.237` (`4.22`) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 3 | **[ARM Cortex-X925 (DGX Spark GB10)](data/arm-cortex-x925-gb10/tpn/20261217-linux-aarch64-7481eea2)** | Linux (`aarch64`) | **`0.563`** | **`1.78`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.563` (27 µs) | `0.166` (`6.01`) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 4 | **[NVIDIA Grace (ARM Neoverse-V2)](data/nvidia-grace-neoverse-v2/tpn/20261217-windows-arm64-7481eea2)** | Windows (`arm64`) | **`0.705`** | **`1.42`** | `MultiplyShiftRX` · `AOT_Rust_Inline` (rustc 1.100.0) | `0.742` (1148 µs) | `0.309` (`3.24`) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 5 | **[NVIDIA Grace (ARM Neoverse-V2)](data/nvidia-grace-neoverse-v2/tpn/20261217-wsl2-aarch64-7481eea2)** | WSL2 (`aarch64`) | **`0.709`** | **`1.41`** | `MultiplyShiftRX` · `AOT_CPP_Native_Scalar` (GCC 13.3.0) | `0.750` (91 µs) | `0.302` (`3.31`) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 6 | **[AMD Ryzen Threadripper PRO 7975WX](data/amd-threadripper-pro-7975wx/tpn/20261217-windows-x86_64-7481eea2)** | Windows (`x86_64`) | **`0.715`** | **`1.40`** | `MultiplyShiftR` · `AOT_CPP_Native_ScalarStore` (Clang 21.1.8) | `0.721` (979 µs) | `0.078` (`12.77`) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 7 | **[AMD Ryzen Threadripper PRO 7975WX](data/amd-threadripper-pro-7975wx/tpn/20261217-linux-x86_64-7481eea2)** | Linux (`x86_64`) | **`0.757`** | **`1.32`** | `Mulshrolate2RX` · `AOT_Rust_Inline` (rustc 1.101.0) | `0.773` (56 µs) | `0.085` (`11.83`) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 8 | **[Intel Xeon W-2275](data/intel-xeon-w-2275/tpn/20261217-linux-x86_64-7481eea2)** | Linux (`x86_64`) | **`0.831`** | **`1.20`** | `MultiplyShiftRX` · `AOT_CPP_Portable_Batch` (GCC 15.2.0) | `0.939` (28 µs) | `0.186` (`5.37`) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 9 | **[ARM Cortex-A725 (DGX Spark GB10)](data/arm-cortex-a725-gb10/tpn/20261217-linux-aarch64-7481eea2)** | Linux (`aarch64`) | **`1.219`** | **`0.82`** | `MultiplyXorShiftMultiplyRX` · `RawDog_SIMD` (RawDog JIT) | `1.219` (86 µs) | `0.475` (`2.11`) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 10 | **[Intel Xeon E5-2698 v4](data/intel-xeon-e5-2698-v4/tpn/20261217-linux-x86_64-7481eea2)** | Linux (`x86_64`) | **`1.592`** | **`0.63`** | `MultiplyShiftRX` · `AOT_CPP_Native_Scalar` (GCC 14.2.0) | `1.956` (54 µs) | `0.453` (`2.21`) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 11 | **[Broadcom BCM2712 (ARM Cortex-A76, Pi 5)](data/arm-cortex-a76-bcm2712/tpn/20261217-linux-aarch64-7481eea2)** | Linux (`aarch64`) | **`2.301`** | **`0.43`** | `MultiplyShiftRX` · `AOT_CPP_Portable_Scalar` (GCC 13.3.0) | — | — | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |

### 2. All 6 Curated Hash Functions (`31K` Lookup, `ns/key` — Lower Is Faster)

| CPU / Platform (`OS`) | `MSRX` | `MSR` | `XSMRX` | `M2RX` | `MXSMRX` | `M4RX` | `CompactPilot` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Intel Core i9-14900K** (Windows) | `0.546` | **`0.459`** | `0.762` | `0.788` | `0.719` | `0.741` | `3.378` |
| **Apple M1** (macOS) | **`0.534`** | `0.535` | `0.614` | `0.578` | `0.631` | `0.683` | `2.856` |
| **ARM Cortex-X925 (DGX Spark GB10)** (Linux) | **`0.563`** | `0.580` | `0.584` | `0.604` | `0.599` | `0.602` | `2.558` |
| **NVIDIA Grace (ARM Neoverse-V2)** (Windows) | **`0.705`** | `0.707` | `0.800` | `0.775` | `0.843` | `0.863` | `3.458` |
| **NVIDIA Grace (ARM Neoverse-V2)** (WSL2) | **`0.709`** | `0.712` | `0.728` | `0.818` | `0.802` | `0.875` | `3.197` |
| **AMD Ryzen Threadripper PRO 7975WX** (Windows) | `0.720` | **`0.715`** | `0.731` | `0.733` | `0.745` | `0.783` | `1.385` |
| **AMD Ryzen Threadripper PRO 7975WX** (Linux) | `0.772` | `0.788` | `0.804` | **`0.757`** | `0.805` | `0.799` | `1.503` |
| **Intel Xeon W-2275** (Linux) | **`0.831`** | `0.832` | `0.991` | `0.975` | `1.136` | `1.077` | `2.533` |
| **ARM Cortex-A725 (DGX Spark GB10)** (Linux) | `1.245` | `1.255` | `1.258` | `1.259` | **`1.219`** | `1.277` | `4.758` |
| **Intel Xeon E5-2698 v4** (Linux) | **`1.592`** | `1.598` | `2.020` | `1.762` | `2.390` | `2.082` | `4.883` |
| **Broadcom BCM2712 (ARM Cortex-A76, Pi 5)** (Linux) | **`2.301`** | `2.301` | `2.344` | `2.494` | `2.909` | `3.065` | `10.608` |

### 3. Online `< 60 µs` JIT Only (`RawDog` SIMD / `LLVM` MCJIT, `ns/key`)

| CPU / Platform (`OS`) | `MSRX` | `MSR` | `XSMRX` | `M2RX` | `MXSMRX` | `M4RX` | Warm Compile |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Apple M1** (macOS) | **`0.536`** | `0.588` | `0.614` | `0.631` | `0.669` | `0.683` | `16.4 µs` |
| **ARM Cortex-X925 (DGX Spark GB10)** (Linux) | **`0.563`** | `0.593` | `1.008` | `0.971` | `1.091` | `0.602` | `26.7 µs` |
| **AMD Ryzen Threadripper PRO 7975WX** (Windows) | **`0.721`** | `0.727` | `0.731` | `0.738` | `0.762` | `0.792` | `978.6 µs` |
| **NVIDIA Grace (ARM Neoverse-V2)** (Windows) | **`0.742`** | `0.748` | `0.800` | `0.796` | `0.843` | `0.863` | `1147.9 µs` |
| **NVIDIA Grace (ARM Neoverse-V2)** (WSL2) | **`0.750`** | `0.765` | `0.812` | `0.818` | `0.869` | `0.875` | `91.3 µs` |
| **AMD Ryzen Threadripper PRO 7975WX** (Linux) | **`0.773`** | `0.788` | `0.804` | `0.783` | `0.808` | `0.815` | `56.2 µs` |
| **Intel Xeon W-2275** (Linux) | **`0.939`** | `0.993` | `0.991` | `1.018` | `1.136` | `1.121` | `28.1 µs` |
| **Intel Core i9-14900K** (Windows) | **`1.128`** | `1.264` | `1.235` | `1.308` | `1.280` | `1.304` | `85.4 µs` |
| **ARM Cortex-A725 (DGX Spark GB10)** (Linux) | `1.245` | `1.255` | `1.258` | `1.259` | **`1.219`** | `1.277` | `85.9 µs` |
| **Intel Xeon E5-2698 v4** (Linux) | **`1.956`** | `2.086` | `2.122` | `2.164` | `2.390` | `2.341` | `54.2 µs` |

<!-- END LEADERBOARD -->

---

## What the Suite Measures & Verifies

Every run evaluates **48 deterministic `Chm01` tables (`c00..c47`) + 5 `CompactPilot` tables**, SHA-256 verified bit-for-bit against [`harness/manifest/manifest.json`](harness/manifest/manifest.json) before timing:

1. **Six Curated Hash Functions**:
   - `MultiplyShiftRX` (`MSRX`) · `MultiplyShiftR` (`MSR`) · `XorShiftMultiplyRX` (`XSMRX`) · `Mulshrolate2RX` (`M2RX`) · `MultiplyXorShiftMultiplyRX` (`MXSMRX`) · `Mulshrolate4RX` (`M4RX`) + `CompactPilot` (`~2.6 bits/key` MPHF).
2. **Execution Tiers**:
   - **Ahead-of-Time (AOT)**: Header-inlined C++17 (`AOT_CPP_Native_Scalar`, `AOT_CPP_Native_Batch`, `AOT_CPP_Portable_Scalar`, `AOT_CPP_Portable_Batch`, `AOT_CPP_Native_ScalarStore`), C11 DSO (`AOT_C_Shared`), and optional Rust `#[inline]` (`AOT_Rust_Inline`).
   - **Online `< 60 µs` JIT**: Dependency-free `RawDog` machine-code JIT (`RawDog_SIMD` `x4`/`x8`/`x16` verified for real NEON/AVX2/AVX-512 vector emission via [`harness/meta.c`](harness/meta.c), plus `RawDog_Emitted_Scalar_Batch` and `RawDog_Scalar_API`) and optional `LLVM` MCJIT (`LLVM_MCJIT_Batch`, `LLVM_MCJIT_Scalar`).
   - **Pure Vectorized Key-Hashing (`HashKeys`)**: Direct `GraphHashKeys16` / `GraphHashKeys` SIMD vertex-pair generation (`NEON`, `AVX2`, `AVX-512`), isolating pure ALU/multiply SIMD pipe throughput (`> 12–23+ Gkeys/s`).
3. **Methodology**:
   - Single-threaded execution (`9` timed samples of `8` full passes = `248,128` queries/sample at `N = 31,016`, reporting median, `Q1`, `Q3`, and minimum `ns/key` after warmup), with **100% per-key output verification** against reference index arrays.

---

## Repository Layout

```text
perfecthash-benchmarks/
├── AGENTS.md                        # Concise root agent playbook
├── agents/                          # Modular per-OS/CPU setup & pinning guides (token-friendly!)
│   ├── macos-apple-silicon.md       # macOS M1–M5 (Base / Pro / Max / Ultra)
│   ├── linux-x86_64.md              # Linux AMD Zen & Intel Core / Xeon
│   ├── linux-arm64.md               # Linux/WSL2 ARM64 (Grace, GB10, Graviton, Pi 5, Orin)
│   ├── windows-x64-arm64.md         # Windows 11 x64 & ARM64 (Core, Ryzen, Snapdragon X, Grace)
│   └── submission-and-privacy.md    # Directory schema, privacy scrubbing, & PR checklist
├── harness/                         # C++17 / C11 / Rust / RawDog / LLVM / HashKeys drivers + SHA-256 manifest
├── scripts/                         # Turnkey runner, slug normalizer, privacy validator, & leaderboard builder
└── data/
    └── <platform-slug>/             # e.g. apple-m1, apple-m4-max, amd-threadripper-pro-7975wx
        └── <github-username>/       # e.g. tpn
            └── <YYYYMMDD-os-arch>/  # submission.json, hardware.json, results.csv, raw/*.jsonl
```

## License

Apache License 2.0 — see [`LICENSE`](LICENSE).
