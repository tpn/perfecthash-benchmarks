# PerfectHash Benchmarks (`perfecthash-benchmarks`)

Reproducible, bit-verified CPU lookup and Speed-of-Light (SOL) benchmarks + community leaderboard for [**PerfectHash**](https://github.com/tpn/perfecthash) across **Apple Silicon (`M1`–`M5`)**, **x86_64 (`AVX2` / `AVX-512`)**, and **ARM64 (`NEON` / `SVE2`)**.

**[View the leaderboard](https://tpn.github.io/perfecthash-benchmarks/)** ·
**[Paper 1 · CPU explorers](https://tpn.github.io/perfecthash-benchmarks/companions/paper1-cpu.html)** ·
**[Paper 2 · GPU explorers](https://tpn.github.io/perfecthash-benchmarks/companions/paper2-gpu.html)**

The interactive paper companions open directly in your browser. They load a
pinned version of Plotly over HTTPS and need no Python or Jupyter installation.

---

## Browser and mobile WebAssembly

Run the [live demo](https://perfecthash.trent.me/demo/) on a phone, tablet or
desktop using the Standard or Thorough preset. **Submit Results** prepares a
three-file contribution under `data-wasm/`. See the [submission and privacy
guide](agents/submission-and-privacy.md#browser-and-mobile-webassembly) before
sharing your device details.

Browser results have a separate leaderboard. Compare throughput and dependent
latency within a dataset, device, OS and browser engine. The native CPU
leaderboard below stays independent of browser submissions.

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

The lookup compiler applies to the winning lookup only. HashKeys shows the ISA
and compiler that built the native entry point. For NEON it also shows which
loop ran. **Observed** comes from timed calls. **Inferred** means the recorded
source and fixture force that path. CompactPilot shows the winning prefetch or
JIT implementation. A driver name such as `c++` identifies the executable only.
**Unknown** means the available evidence cannot establish that field.
A dash marks a missing measurement.

[Leaders CSV](data/leaderboard.csv) · [Leaders JSON](data/leaderboard.json) ·
[All runs CSV](data/all_runs.csv) · [All runs JSON](data/all_runs.json)

<!-- BEGIN LEADERBOARD -->

### 1. Fastest 31K Lookup Leaderboard (`128 KiB` Table — Best Validated Run per Platform/OS)

| Rank | CPU / Platform | OS (`Arch`) | Best (`ns/key`) | `Gkeys/s` | Winning Hash · Tier (Lookup Compiler) | Online JIT (`ns/key`) | `HashKeys` (`ns` · `Gk/s`)<br>ISA · NEON Dispatch · Build Compiler | `PerfectHash` SHA | By |
| :---: | :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: |
| 1 | **[Apple M4 Pro](data/apple-m4-pro/themathgeek13/20261231-macos-arm64-4b9f128a)** | macOS (`arm64`) | **`0.321`** | **`3.12`** | `MultiplyShiftRX` · `AOT_CPP_Portable_Scalar` (AppleClang 17.0.0) | `0.344` (13 µs) | `0.082` (`12.26`)<br>NEON · static (observed) · AppleClang 17.0.0.17000013 build | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@themathgeek13](https://github.com/themathgeek13) |
| 2 | **[Apple M5](data/apple-m5/rohrao/20261231-macos-arm64-4b9f128a)** | macOS (`arm64`) | **`0.333`** | **`3.00`** | `MultiplyShiftR` · `AOT_CPP_Portable_Scalar` (AppleClang 21.0.0) | `0.365` (13 µs) | `0.089` (`11.22`)<br>NEON · static (observed) · AppleClang 21.0.0.21000101 build | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@rohrao](https://github.com/rohrao) |
| 3 | **[AMD EPYC 9575F](data/amd-epyc-9575f/tpn/20261218-linux-x86_64-ca03b8cc)** | Linux (`x86_64`) | **`0.417`** | **`2.40`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.417` (27 µs) | `0.041` (`24.18`)<br>AVX-512 · unknown | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 4 | **[Intel Core i9-14900K](data/intel-core-i9-14900k/tpn/20261225-windows-amd64-4b9f128a)** | Windows (`amd64`) | **`0.426`** | **`2.35`** | `Mulshrolate2RX` · `AOT_CPP_Native_Scalar` (Clang 22.1.3) | `0.439` (37 µs) | `0.101` (`9.87`)<br>AVX2 · MSVC 19.52.37032 | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@tpn](https://github.com/tpn) |
| 5 | **[Apple M1](data/apple-m1/tpn/20261225-macos-arm64-4b9f128a)** | macOS (`arm64`) | **`0.472`** | **`2.12`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.472` (15 µs) | `0.108` (`9.25`)<br>NEON · static (inferred) · clang++ build | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@tpn](https://github.com/tpn) |
| 6 | **[NVIDIA RTX Spark N1X (ARM Cortex-X925)](data/arm-cortex-x925-n1x/tpn/20261225-windows-arm64-4b9f128a)** | Windows (`arm64`) | **`0.492`** | **`2.03`** | `MultiplyShiftRX` · `AOT_CPP_Portable_Scalar` (Clang 23.1.6) | `0.516` (133 µs) | `0.131` (`7.65`)<br>NEON · unknown dispatch · MSVC 19.51.36260 build | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@tpn](https://github.com/tpn) |
| 7 | **[ARM Cortex-X925 (GB10)](data/arm-cortex-x925-gb10/tpn/20261225-linux-aarch64-4b9f128a)** | Linux (`aarch64`) | **`0.504`** | **`1.98`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.504` (25 µs) | `0.079` (`12.67`)<br>NEON · static (inferred) · c++ build | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@tpn](https://github.com/tpn) |
| 8 | **[AMD Ryzen 9 7950X3D (Freq CCD)](data/amd-ryzen-9-7950x3d-freq/tpn/20261226-windows-amd64-61cba693-xmp6000-ccd1-freq)** | Windows (`amd64`) | **`0.569`** | **`1.76`** | `MultiplyXorShiftMultiplyRX` · `RawDog_SIMD` (RawDog JIT) | `0.569` (31 µs) | `0.056` (`18.00`)<br>AVX2 · MSVC 19.52.37035.0 | [`61cba693`](https://github.com/tpn/perfecthash/commit/61cba69366dcb3857cc73b83f55fb603b8afcc25) | [@tpn](https://github.com/tpn) |
| 9 | **[Intel Xeon Platinum 8570](data/intel-xeon-platinum-8570/tpn/20261225-linux-x86_64-4b9f128a)** | Linux (`x86_64`) | **`0.587`** | **`1.70`** | `MultiplyXorShiftMultiplyRX` · `AOT_Rust_Inline` (rustc 1.87.0) | `0.648` (26 µs) | `0.092` (`10.91`)<br>AVX-512 · c++ | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@tpn](https://github.com/tpn) |
| 10 | **[Intel Xeon Platinum 8568CXL](data/intel-xeon-platinum-8568cxl/tpn/20261218-linux-x86_64-ca03b8cc)** | Linux (`x86_64`) | **`0.620`** | **`1.61`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.620` (39 µs) | `0.118` (`8.48`)<br>AVX-512 · unknown | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 11 | **[AMD Ryzen Threadripper PRO 7975WX](data/amd-threadripper-pro-7975wx/tpn/20261225-windows-amd64-4b9f128a)** | Windows (`amd64`) | **`0.622`** | **`1.61`** | `MultiplyXorShiftMultiplyRX` · `RawDog_SIMD` (RawDog JIT) | `0.622` (28 µs) | `0.057` (`17.63`)<br>AVX2 · MSVC 19.52.37029 | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@tpn](https://github.com/tpn) |
| 12 | **[Apple M3 Pro](data/apple-m3-pro/nv-jamesg/20261231-macos-arm64-4b9f128a)** | macOS (`arm64`) | **`0.633`** | **`1.58`** | `MultiplyShiftRX` · `AOT_CPP_Portable_Scalar` (AppleClang 21.0.0) | `0.931` (16 µs) | `0.093` (`10.76`)<br>NEON · static (observed) · AppleClang 21.0.0.21000101 build | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@nv-jamesg](https://github.com/nv-jamesg) |
| 13 | **[Intel Xeon 6980P](data/intel-xeon-6980p/tpn/20261218-linux-x86_64-ca03b8cc)** | Linux (`x86_64`) | **`0.640`** | **`1.56`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.640` (74 µs) | `0.139` (`7.19`)<br>AVX-512 · unknown | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 14 | **[AMD Ryzen 9 7950X3D (3D V-Cache)](data/amd-ryzen-9-7950x3d-vcache/tpn/20261226-windows-amd64-61cba693-xmp6000-ccd0-vcache)** | Windows (`amd64`) | **`0.654`** | **`1.53`** | `MultiplyXorShiftMultiplyRX` · `RawDog_SIMD` (RawDog JIT) | `0.654` (36 µs) | `0.104` (`9.62`)<br>AVX-512 · MSVC 19.52.37035.0 | [`61cba693`](https://github.com/tpn/perfecthash/commit/61cba69366dcb3857cc73b83f55fb603b8afcc25) | [@tpn](https://github.com/tpn) |
| 15 | **[NVIDIA Grace (ARM Neoverse-V2)](data/nvidia-grace-neoverse-v2/tpn/20261225-linux-aarch64-4b9f128a)** | Linux (`aarch64`) | **`0.664`** | **`1.51`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.664` (39 µs) | `0.129` (`7.72`)<br>NEON · static (inferred) · c++ build | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@tpn](https://github.com/tpn) |
| 16 | **[NVIDIA Grace (ARM Neoverse-V2)](data/nvidia-grace-neoverse-v2/tpn/20261218-wsl2-aarch64-ca03b8cc)** | WSL2 (`aarch64`) | **`0.676`** | **`1.48`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.676` (93 µs) | `0.165` (`6.05`)<br>NEON · static (inferred) · unknown build | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 17 | **[NVIDIA Grace (ARM Neoverse-V2)](data/nvidia-grace-neoverse-v2/tpn/20261218-windows-arm64-ca03b8cc)** | Windows (`arm64`) | **`0.676`** | **`1.48`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.676` (566 µs) | `0.168` (`5.94`)<br>NEON · static (inferred) · MSVC build | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 18 | **[AMD Ryzen Threadripper PRO 7975WX](data/amd-threadripper-pro-7975wx/tpn/20261225-linux-x86_64-4b9f128a)** | Linux (`x86_64`) | **`0.723`** | **`1.38`** | `MultiplyXorShiftMultiplyRX` · `RawDog_SIMD` (RawDog JIT) | `0.723` (40 µs) | `0.064` (`15.65`)<br>AVX2 · c++ | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@tpn](https://github.com/tpn) |
| 19 | **[Intel Xeon W-2275](data/intel-xeon-w-2275/tpn/20261217-linux-x86_64-7481eea2)** | Linux (`x86_64`) | **`0.831`** | **`1.20`** | `MultiplyShiftRX` · `AOT_CPP_Portable_Batch` (GCC 15.2.0) | `0.939` (28 µs) | `0.186` (`5.37`)<br>AVX-512 · unknown | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 20 | **[AMD EPYC 9754](data/amd-epyc-9754/tpn/20261225-linux-x86_64-4b9f128a)** | Linux (`x86_64`) | **`1.046`** | **`0.96`** | `MultiplyXorShiftMultiplyRX` · `RawDog_SIMD` (RawDog JIT) | `1.046` (52 µs) | `0.093` (`10.76`)<br>AVX2 · c++ | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@tpn](https://github.com/tpn) |
| 21 | **[ARM Cortex-A725 (GB10)](data/arm-cortex-a725-gb10/tpn/20261225-linux-aarch64-4b9f128a)** | Linux (`aarch64`) | **`1.212`** | **`0.83`** | `MultiplyXorShiftMultiplyRX` · `RawDog_SIMD` (RawDog JIT) | `1.212` (46 µs) | `0.271` (`3.69`)<br>NEON · static (inferred) · c++ build | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@tpn](https://github.com/tpn) |
| 22 | **[Intel Core i9-11950H](data/intel-core-i9-11950h/tpn/20261225-linux-x86_64-4b9f128a)** | Linux (`x86_64`) | **`1.462`** | **`0.68`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `1.462` (79 µs) | `0.288` (`3.47`)<br>AVX-512 · c++ | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@tpn](https://github.com/tpn) |
| 23 | **[Intel Xeon E5-2698 v4](data/intel-xeon-e5-2698-v4/tpn/20261217-linux-x86_64-7481eea2)** | Linux (`x86_64`) | **`1.592`** | **`0.63`** | `MultiplyShiftRX` · `AOT_CPP_Native_Scalar` (GCC 14.2.0) | `1.956` (54 µs) | `0.453` (`2.21`)<br>AVX2 · unknown | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 24 | **[Broadcom BCM2712 (ARM Cortex-A76)](data/arm-cortex-a76-rpi5/tpn/20261225-linux-aarch64-4b9f128a)** | Linux (`aarch64`) | **`1.898`** | **`0.53`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `1.898` (47 µs) | `0.485` (`2.06`)<br>NEON · static (inferred) · c++ build | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | [@tpn](https://github.com/tpn) |
| 25 | **[Broadcom BCM2712 (ARM Cortex-A76)](data/arm-cortex-a76-bcm2712/tpn/20261218-linux-aarch64-ca03b8cc)** | Linux (`aarch64`) | **`2.153`** | **`0.46`** | `MultiplyShiftRX` · `AOT_Rust_Inline` (rustc 1.63.0) | — | — | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 26 | **[NVIDIA Jetson Orin Nano (ARM Cortex-A78AE)](data/arm-cortex-a78ae-orin/tpn/20261218-linux-aarch64-ca03b8cc)** | Linux (`aarch64`) | **`2.799`** | **`0.36`** | `MultiplyShiftRX` · `AOT_CPP_Portable_Scalar` (GCC 13.3.0) | `2.871` (130 µs) | `0.691` (`1.45`)<br>NEON · static (inferred) · unknown build | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |

### 2. All 6 Curated Hash Functions (`31K` Lookup, `ns/key` — Lower Is Faster)

| CPU / Platform (`OS`) | `MSRX` | `MSR` | `XSMRX` | `M2RX` | `MXSMRX` | `M4RX` | `CompactPilot` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Apple M4 Pro** (macOS) | **`0.321`** | `0.326` | `0.380` | `0.344` | `0.358` | `0.407` | `1.568`<br>Prefetch · Scalar · AppleClang 17.0.0.17000013 |
| **Apple M5** (macOS) | `0.338` | **`0.333`** | `0.400` | `0.351` | `0.413` | `0.440` | `1.703`<br>Prefetch · Scalar · AppleClang 21.0.0.21000101 |
| **AMD EPYC 9575F** (Linux) | **`0.417`** | `0.419` | `0.423` | `0.429` | `0.440` | `0.446` | `1.322`<br>RawDog JIT · AVX-512 |
| **Intel Core i9-14900K** (Windows) | `0.439` | `0.447` | `0.434` | **`0.426`** | `0.455` | `0.479` | `1.524`<br>RawDog JIT · AVX2 |
| **Apple M1** (macOS) | **`0.472`** | `0.495` | `0.517` | `0.528` | `0.559` | `0.571` | `2.555`<br>Prefetch · Scalar · clang++ |
| **NVIDIA RTX Spark N1X (ARM Cortex-X925)** (Windows) | **`0.492`** | `0.498` | `0.534` | `0.518` | `0.535` | `0.559` | `2.170`<br>Prefetch · Scalar · MSVC 19.51.36260 |
| **ARM Cortex-X925 (GB10)** (Linux) | **`0.504`** | `0.507` | `0.516` | `0.518` | `0.519` | `0.537` | `2.394`<br>Prefetch · Scalar · c++ |
| **AMD Ryzen 9 7950X3D (Freq CCD)** (Windows) | `0.591` | `0.594` | `0.603` | `0.597` | **`0.569`** | `0.603` | `1.182`<br>RawDog JIT · AVX-512 |
| **Intel Xeon Platinum 8570** (Linux) | `0.642` | `0.634` | `0.592` | `0.631` | **`0.587`** | `0.625` | `2.165`<br>RawDog JIT · AVX-512 |
| **Intel Xeon Platinum 8568CXL** (Linux) | **`0.620`** | `0.658` | `0.680` | `0.712` | `0.797` | `0.819` | `2.155`<br>RawDog JIT · AVX-512 |
| **AMD Ryzen Threadripper PRO 7975WX** (Windows) | `0.678` | `0.637` | `0.648` | `0.650` | **`0.622`** | `0.643` | `1.268`<br>RawDog JIT · AVX-512 |
| **Apple M3 Pro** (macOS) | **`0.633`** | `0.726` | `0.715` | `0.677` | `0.931` | `0.710` | `1.887`<br>Prefetch · Scalar · AppleClang 21.0.0.21000101 |
| **Intel Xeon 6980P** (Linux) | **`0.640`** | `0.679` | `0.701` | `0.730` | `0.819` | `0.839` | `2.029`<br>RawDog JIT · AVX2 |
| **AMD Ryzen 9 7950X3D (3D V-Cache)** (Windows) | `0.671` | `0.673` | `0.673` | `0.681` | **`0.654`** | `0.672` | `1.288`<br>RawDog JIT · AVX-512 |
| **NVIDIA Grace (ARM Neoverse-V2)** (Linux) | **`0.664`** | `0.667` | `0.687` | `0.703` | `0.714` | `0.743` | `2.868`<br>Prefetch · Scalar · c++ |
| **NVIDIA Grace (ARM Neoverse-V2)** (WSL2) | **`0.676`** | `0.684` | `0.715` | `0.704` | `0.723` | `0.761` | `3.145`<br>Prefetch · Scalar · unknown |
| **NVIDIA Grace (ARM Neoverse-V2)** (Windows) | **`0.676`** | `0.681` | `0.711` | `0.708` | `0.730` | `0.751` | `3.426`<br>Prefetch · Scalar · MSVC |
| **AMD Ryzen Threadripper PRO 7975WX** (Linux) | `0.746` | `0.752` | `0.751` | `0.741` | **`0.723`** | `0.752` | `1.506`<br>RawDog JIT · AVX-512 |
| **Intel Xeon W-2275** (Linux) | **`0.831`** | `0.832` | `0.991` | `0.975` | `1.136` | `1.077` | `2.533`<br>RawDog JIT · AVX-512 |
| **AMD EPYC 9754** (Linux) | `1.083` | `1.088` | `1.089` | `1.091` | **`1.046`** | `1.097` | `2.101`<br>RawDog JIT · AVX-512 |
| **ARM Cortex-A725 (GB10)** (Linux) | `1.246` | `1.251` | `1.256` | `1.255` | **`1.212`** | `1.264` | `4.207`<br>Prefetch · Scalar · c++ |
| **Intel Core i9-11950H** (Linux) | **`1.462`** | `1.579` | `1.634` | `1.680` | `1.923` | `1.921` | `4.537`<br>RawDog JIT · AVX-512 |
| **Intel Xeon E5-2698 v4** (Linux) | **`1.592`** | `1.598` | `2.020` | `1.762` | `2.390` | `2.082` | `4.883`<br>RawDog JIT · AVX2 |
| **Broadcom BCM2712 (ARM Cortex-A76)** (Linux) | **`1.898`** | `1.923` | `2.085` | `2.036` | `2.209` | `2.283` | `8.746`<br>Prefetch · Scalar · c++ |
| **Broadcom BCM2712 (ARM Cortex-A76)** (Linux) | **`2.153`** | `2.167` | `2.195` | `2.494` | `2.877` | `2.972` | `10.610`<br>Prefetch · Scalar · unknown |
| **NVIDIA Jetson Orin Nano (ARM Cortex-A78AE)** (Linux) | **`2.799`** | `2.807` | `3.109` | `3.133` | `3.211` | `3.335` | `9.407`<br>Prefetch · Scalar · unknown |

### 3. Online `< 60 µs` JIT Only (`RawDog` SIMD / `LLVM` MCJIT, `ns/key`)

| CPU / Platform (`OS`) | `MSRX` | `MSR` | `XSMRX` | `M2RX` | `MXSMRX` | `M4RX` | Warm Compile |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Apple M4 Pro** (macOS) | `0.353` | `0.382` | `0.380` | **`0.344`** | `0.358` | `0.407` | `13.4 µs` |
| **Apple M5** (macOS) | **`0.365`** | `0.379` | `0.400` | `0.382` | `0.413` | `0.440` | `13.0 µs` |
| **AMD EPYC 9575F** (Linux) | **`0.417`** | `0.419` | `0.423` | `0.429` | `0.440` | `0.446` | `27.0 µs` |
| **Intel Core i9-14900K** (Windows) | **`0.439`** | `0.463` | `0.480` | `0.504` | `0.562` | `0.575` | `37.2 µs` |
| **Apple M1** (macOS) | **`0.472`** | `0.495` | `0.517` | `0.528` | `0.559` | `0.571` | `15.4 µs` |
| **ARM Cortex-X925 (GB10)** (Linux) | **`0.504`** | `0.507` | `0.516` | `0.518` | `0.519` | `0.537` | `24.6 µs` |
| **NVIDIA RTX Spark N1X (ARM Cortex-X925)** (Windows) | `0.519` | **`0.516`** | `0.553` | `0.563` | `0.535` | `0.559` | `133.2 µs` |
| **AMD Ryzen 9 7950X3D (Freq CCD)** (Windows) | `0.591` | `0.594` | `0.603` | `0.597` | **`0.569`** | `0.603` | `30.8 µs` |
| **Intel Xeon Platinum 8568CXL** (Linux) | **`0.620`** | `0.658` | `0.680` | `0.712` | `0.797` | `0.819` | `38.8 µs` |
| **AMD Ryzen Threadripper PRO 7975WX** (Windows) | `0.697` | `0.637` | `0.648` | `0.650` | **`0.622`** | `0.643` | `27.8 µs` |
| **Intel Xeon 6980P** (Linux) | **`0.640`** | `0.679` | `0.701` | `0.730` | `0.819` | `0.839` | `73.7 µs` |
| **Intel Xeon Platinum 8570** (Linux) | **`0.648`** | `0.683` | `0.703` | `0.739` | `0.836` | `0.855` | `26.1 µs` |
| **AMD Ryzen 9 7950X3D (3D V-Cache)** (Windows) | `0.671` | `0.673` | `0.673` | `0.681` | **`0.654`** | `0.672` | `36.3 µs` |
| **NVIDIA Grace (ARM Neoverse-V2)** (Linux) | **`0.664`** | `0.667` | `0.687` | `0.703` | `0.714` | `0.743` | `38.9 µs` |
| **NVIDIA Grace (ARM Neoverse-V2)** (WSL2) | **`0.676`** | `0.684` | `0.715` | `0.704` | `0.723` | `0.761` | `92.6 µs` |
| **NVIDIA Grace (ARM Neoverse-V2)** (Windows) | **`0.676`** | `0.681` | `0.711` | `0.708` | `0.730` | `0.751` | `565.5 µs` |
| **AMD Ryzen Threadripper PRO 7975WX** (Linux) | `0.746` | `0.752` | `0.751` | `0.751` | **`0.723`** | `0.752` | `40.4 µs` |
| **Apple M3 Pro** (macOS) | `1.002` | `1.005` | `0.959` | `1.006` | **`0.931`** | `0.987` | `16.3 µs` |
| **Intel Xeon W-2275** (Linux) | **`0.939`** | `0.993` | `0.991` | `1.018` | `1.136` | `1.121` | `28.1 µs` |
| **AMD EPYC 9754** (Linux) | `1.083` | `1.088` | `1.089` | `1.091` | **`1.046`** | `1.097` | `51.9 µs` |
| **ARM Cortex-A725 (GB10)** (Linux) | `1.246` | `1.251` | `1.256` | `1.255` | **`1.212`** | `1.264` | `46.0 µs` |
| **Intel Core i9-11950H** (Linux) | **`1.462`** | `1.579` | `1.634` | `1.680` | `1.923` | `1.921` | `79.2 µs` |
| **Broadcom BCM2712 (ARM Cortex-A76)** (Linux) | **`1.898`** | `1.923` | `2.085` | `2.036` | `2.209` | `2.283` | `47.2 µs` |
| **Intel Xeon E5-2698 v4** (Linux) | **`1.956`** | `2.086` | `2.122` | `2.164` | `2.390` | `2.341` | `54.2 µs` |
| **NVIDIA Jetson Orin Nano (ARM Cortex-A78AE)** (Linux) | **`2.871`** | `2.920` | `3.109` | `3.133` | `3.211` | `3.335` | `130.1 µs` |

### 4. Longitudinal Revision & Compiler History (Platforms with Multiple Runs)

| CPU / Platform (`OS`) | Run Directory | `PerfectHash` SHA | Lookup Compiler | Best Lookup (`ns/key`) | Online JIT (`ns/key`) | `HashKeys` (`ns/key`)<br>ISA · NEON Dispatch · Build Compiler | CompactPilot (`ns/key`) | By |
| :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **AMD EPYC 9575F** (Linux) | [`20261218-linux-x86_64-ca03b8cc`](data/amd-epyc-9575f/tpn/20261218-linux-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.417` | `0.417` | `0.041`<br>AVX-512 · unknown | `1.322`<br>RawDog JIT · AVX-512 | @tpn |
| **AMD EPYC 9575F** (Linux) | [`20261225-linux-x86_64-4b9f128a`](data/amd-epyc-9575f/tpn/20261225-linux-x86_64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | RawDog JIT | `0.419` | `0.419` | `0.040`<br>AVX-512 · c++ | `1.303`<br>RawDog JIT · AVX-512 | @tpn |
| **AMD EPYC 9754** (Linux) | [`20261218-linux-x86_64-ca03b8cc`](data/amd-epyc-9754/tpn/20261218-linux-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `1.065` | `1.065` | `0.122`<br>AVX2 · unknown | `2.104`<br>RawDog JIT · AVX-512 | @tpn |
| **AMD EPYC 9754** (Linux) | [`20261225-linux-x86_64-4b9f128a`](data/amd-epyc-9754/tpn/20261225-linux-x86_64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | RawDog JIT | `1.046` | `1.046` | `0.093`<br>AVX2 · c++ | `2.101`<br>RawDog JIT · AVX-512 | @tpn |
| **AMD Ryzen Threadripper PRO 7975WX** (Linux) | [`20261217-linux-x86_64-7481eea2`](data/amd-threadripper-pro-7975wx/tpn/20261217-linux-x86_64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | rustc 1.101.0 | `0.757` | `0.773` | `0.085`<br>AVX2 · unknown | `1.503`<br>RawDog JIT · AVX-512 | @tpn |
| **AMD Ryzen Threadripper PRO 7975WX** (Linux) | [`20261218-linux-x86_64-ca03b8cc`](data/amd-threadripper-pro-7975wx/tpn/20261218-linux-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.726` | `0.726` | `0.084`<br>AVX2 · unknown | `1.502`<br>RawDog JIT · AVX-512 | @tpn |
| **AMD Ryzen Threadripper PRO 7975WX** (Linux) | [`20261225-linux-x86_64-4b9f128a`](data/amd-threadripper-pro-7975wx/tpn/20261225-linux-x86_64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | RawDog JIT | `0.723` | `0.723` | `0.064`<br>AVX2 · c++ | `1.506`<br>RawDog JIT · AVX-512 | @tpn |
| **AMD Ryzen Threadripper PRO 7975WX** (Windows) | [`20261217-windows-x86_64-7481eea2`](data/amd-threadripper-pro-7975wx/tpn/20261217-windows-x86_64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | Clang 21.1.8 | `0.715` | `0.721` | `0.078`<br>AVX-512 · MSVC | `1.385`<br>RawDog JIT · AVX-512 | @tpn |
| **AMD Ryzen Threadripper PRO 7975WX** (Windows) | [`20261218-windows-x86_64-ca03b8cc`](data/amd-threadripper-pro-7975wx/tpn/20261218-windows-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.679` | `0.679` | `0.074`<br>AVX-512 · MSVC | `1.259`<br>RawDog JIT · AVX-512 | @tpn |
| **AMD Ryzen Threadripper PRO 7975WX** (Windows) | [`20261225-windows-amd64-4b9f128a`](data/amd-threadripper-pro-7975wx/tpn/20261225-windows-amd64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | RawDog JIT | `0.622` | `0.622` | `0.057`<br>AVX2 · MSVC 19.52.37029 | `1.268`<br>RawDog JIT · AVX-512 | @tpn |
| **Apple M1** (macOS) | [`20261217-macos-arm64-7481eea2`](data/apple-m1/tpn/20261217-macos-arm64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | AppleClang 17.0.0 | `0.534` | `0.536` | `0.237`<br>NEON · static (inferred) · unknown build | `2.856`<br>RawDog JIT · NEON-staging | @tpn |
| **Apple M1** (macOS) | [`20261218-macos-arm64-ca03b8cc`](data/apple-m1/tpn/20261218-macos-arm64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.472` | `0.472` | `0.106`<br>NEON · static (inferred) · unknown build | `2.852`<br>RawDog JIT · NEON-staging | @tpn |
| **Apple M1** (macOS) | [`20261225-macos-arm64-4b9f128a`](data/apple-m1/tpn/20261225-macos-arm64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | RawDog JIT | `0.472` | `0.472` | `0.108`<br>NEON · static (inferred) · clang++ build | `2.555`<br>Prefetch · Scalar · clang++ | @tpn |
| **ARM Cortex-A725 (DGX Spark GB10)** (Linux) | [`20261217-linux-aarch64-7481eea2`](data/arm-cortex-a725-gb10/tpn/20261217-linux-aarch64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | RawDog JIT | `1.219` | `1.219` | `0.475`<br>NEON · static (inferred) · unknown build | `4.758`<br>Prefetch · Scalar · unknown | @tpn |
| **ARM Cortex-A725 (DGX Spark GB10)** (Linux) | [`20261218-linux-aarch64-ca03b8cc`](data/arm-cortex-a725-gb10/tpn/20261218-linux-aarch64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `1.215` | `1.215` | `0.316`<br>NEON · static (inferred) · unknown build | `4.757`<br>Prefetch · Scalar · unknown | @tpn |
| **ARM Cortex-A725 (GB10)** (Linux) | [`20261225-linux-aarch64-4b9f128a`](data/arm-cortex-a725-gb10/tpn/20261225-linux-aarch64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | RawDog JIT | `1.212` | `1.212` | `0.271`<br>NEON · static (inferred) · c++ build | `4.207`<br>Prefetch · Scalar · c++ | @tpn |
| **Broadcom BCM2712 (ARM Cortex-A76)** (Linux) | [`20261217-linux-aarch64-7481eea2`](data/arm-cortex-a76-bcm2712/tpn/20261217-linux-aarch64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | GCC 13.3.0 | `2.301` | — | — | `10.608`<br>Prefetch · Scalar · unknown | @tpn |
| **Broadcom BCM2712 (ARM Cortex-A76)** (Linux) | [`20261218-linux-aarch64-ca03b8cc`](data/arm-cortex-a76-bcm2712/tpn/20261218-linux-aarch64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | rustc 1.63.0 | `2.153` | — | — | `10.610`<br>Prefetch · Scalar · unknown | @tpn |
| **NVIDIA Jetson Orin Nano (ARM Cortex-A78AE)** (Linux) | [`20261218-linux-aarch64-ca03b8cc`](data/arm-cortex-a78ae-orin/tpn/20261218-linux-aarch64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | GCC 13.3.0 | `2.799` | `2.871` | `0.691`<br>NEON · static (inferred) · unknown build | `9.407`<br>Prefetch · Scalar · unknown | @tpn |
| **NVIDIA Jetson Orin Nano (ARM Cortex-A78AE)** (Linux) | [`20261225-linux-aarch64-4b9f128a`](data/arm-cortex-a78ae-orin/tpn/20261225-linux-aarch64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | GCC 13.3.0 | `2.801` | `2.810` | `0.636`<br>NEON · static (inferred) · c++ build | `9.096`<br>Prefetch · Scalar · c++ | @tpn |
| **ARM Cortex-X925 (DGX Spark GB10)** (Linux) | [`20261217-linux-aarch64-7481eea2`](data/arm-cortex-x925-gb10/tpn/20261217-linux-aarch64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | RawDog JIT | `0.563` | `0.563` | `0.166`<br>NEON · static (inferred) · unknown build | `2.558`<br>RawDog JIT · NEON-staging | @tpn |
| **ARM Cortex-X925 (DGX Spark GB10)** (Linux) | [`20261218-linux-aarch64-ca03b8cc`](data/arm-cortex-x925-gb10/tpn/20261218-linux-aarch64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.514` | `0.514` | `0.092`<br>NEON · static (inferred) · unknown build | `2.558`<br>RawDog JIT · NEON-staging | @tpn |
| **ARM Cortex-X925 (GB10)** (Linux) | [`20261225-linux-aarch64-4b9f128a`](data/arm-cortex-x925-gb10/tpn/20261225-linux-aarch64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | RawDog JIT | `0.504` | `0.504` | `0.079`<br>NEON · static (inferred) · c++ build | `2.394`<br>Prefetch · Scalar · c++ | @tpn |
| **Intel Core i9-14900K** (Windows) | [`20261217-windows-x86_64-7481eea2`](data/intel-core-i9-14900k/tpn/20261217-windows-x86_64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | Clang 22.1.3 | `0.459` | `1.128` | `0.286`<br>AVX2 · MSVC | `3.378`<br>RawDog JIT · AVX2 | @tpn |
| **Intel Core i9-14900K** (Windows) | [`20261218-windows-x86_64-ca03b8cc`](data/intel-core-i9-14900k/tpn/20261218-windows-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | Clang 22.1.3 | `0.444` | `1.072` | `0.285`<br>AVX2 · MSVC | `3.261`<br>RawDog JIT · AVX2 | @tpn |
| **Intel Core i9-14900K** (Windows) | [`20261225-windows-amd64-4b9f128a`](data/intel-core-i9-14900k/tpn/20261225-windows-amd64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | Clang 22.1.3 | `0.426` | `0.439` | `0.101`<br>AVX2 · MSVC 19.52.37032 | `1.524`<br>RawDog JIT · AVX2 | @tpn |
| **Intel Xeon 6980P** (Linux) | [`20261218-linux-x86_64-ca03b8cc`](data/intel-xeon-6980p/tpn/20261218-linux-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.640` | `0.640` | `0.139`<br>AVX-512 · unknown | `2.029`<br>RawDog JIT · AVX2 | @tpn |
| **Intel Xeon 6980P** (Linux) | [`20261225-linux-x86_64-4b9f128a`](data/intel-xeon-6980p/tpn/20261225-linux-x86_64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | RawDog JIT | `0.668` | `0.668` | `0.102`<br>AVX-512 · c++ | `2.028`<br>RawDog JIT · AVX2 | @tpn |
| **Intel Xeon E5-2698 v4** (Linux) | [`20261217-linux-x86_64-7481eea2`](data/intel-xeon-e5-2698-v4/tpn/20261217-linux-x86_64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | GCC 14.2.0 | `1.592` | `1.956` | `0.453`<br>AVX2 · unknown | `4.883`<br>RawDog JIT · AVX2 | @tpn |
| **Intel Xeon E5-2698 v4** (Linux) | [`20261218-linux-x86_64-ca03b8cc`](data/intel-xeon-e5-2698-v4/tpn/20261218-linux-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | GCC 14.2.0 | `1.661` | `1.971` | `0.468`<br>AVX2 · unknown | `4.879`<br>RawDog JIT · AVX2 | @tpn |
| **Intel Xeon E5-2698 v4** (Linux) | [`20261225-linux-x86_64-4b9f128a`](data/intel-xeon-e5-2698-v4/tpn/20261225-linux-x86_64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | GCC 14.2.0 | `1.634` | `1.870` | `0.427`<br>AVX2 · c++ | `4.879`<br>RawDog JIT · AVX2 | @tpn |
| **Intel Xeon Platinum 8570** (Linux) | [`20261218-linux-x86_64-ca03b8cc`](data/intel-xeon-platinum-8570/tpn/20261218-linux-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | rustc 1.87.0 | `0.591` | `0.624` | `0.122`<br>AVX-512 · unknown | `2.161`<br>RawDog JIT · AVX-512 | @tpn |
| **Intel Xeon Platinum 8570** (Linux) | [`20261225-linux-x86_64-4b9f128a`](data/intel-xeon-platinum-8570/tpn/20261225-linux-x86_64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | rustc 1.87.0 | `0.587` | `0.648` | `0.092`<br>AVX-512 · c++ | `2.165`<br>RawDog JIT · AVX-512 | @tpn |
| **Intel Xeon W-2275** (Linux) | [`20261217-linux-x86_64-7481eea2`](data/intel-xeon-w-2275/tpn/20261217-linux-x86_64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | GCC 15.2.0 | `0.831` | `0.939` | `0.186`<br>AVX-512 · unknown | `2.533`<br>RawDog JIT · AVX-512 | @tpn |
| **Intel Xeon W-2275** (Linux) | [`20261218-linux-x86_64-ca03b8cc`](data/intel-xeon-w-2275/tpn/20261218-linux-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.833` | `0.833` | `0.184`<br>AVX-512 · unknown | `2.560`<br>RawDog JIT · AVX-512 | @tpn |
| **Intel Xeon W-2275** (Linux) | [`20261225-linux-x86_64-4b9f128a`](data/intel-xeon-w-2275/tpn/20261225-linux-x86_64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | RawDog JIT | `0.864` | `0.864` | `0.131`<br>AVX-512 · c++ | `2.670`<br>RawDog JIT · AVX-512 | @tpn |
| **NVIDIA Grace (ARM Neoverse-V2)** (Linux) | [`20261218-linux-aarch64-ca03b8cc`](data/nvidia-grace-neoverse-v2/tpn/20261218-linux-aarch64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.682` | `0.682` | `0.159`<br>NEON · static (inferred) · unknown build | `3.155`<br>Prefetch · Scalar · unknown | @tpn |
| **NVIDIA Grace (ARM Neoverse-V2)** (Linux) | [`20261225-linux-aarch64-4b9f128a`](data/nvidia-grace-neoverse-v2/tpn/20261225-linux-aarch64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | RawDog JIT | `0.664` | `0.664` | `0.129`<br>NEON · static (inferred) · c++ build | `2.868`<br>Prefetch · Scalar · c++ | @tpn |
| **NVIDIA Grace (ARM Neoverse-V2)** (Linux) | [`20261225-linux-aarch64-4b9f128a-r2`](data/nvidia-grace-neoverse-v2/tpn/20261225-linux-aarch64-4b9f128a-r2) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | RawDog JIT | `0.688` | `0.688` | `0.134`<br>NEON · static (inferred) · c++ build | `2.958`<br>Prefetch · Scalar · c++ | @tpn |
| **NVIDIA Grace (ARM Neoverse-V2)** (WSL2) | [`20261217-wsl2-aarch64-7481eea2`](data/nvidia-grace-neoverse-v2/tpn/20261217-wsl2-aarch64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | GCC 13.3.0 | `0.709` | `0.750` | `0.302`<br>NEON · static (inferred) · unknown build | `3.197`<br>Prefetch · Scalar · unknown | @tpn |
| **NVIDIA Grace (ARM Neoverse-V2)** (WSL2) | [`20261218-wsl2-aarch64-ca03b8cc`](data/nvidia-grace-neoverse-v2/tpn/20261218-wsl2-aarch64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.676` | `0.676` | `0.165`<br>NEON · static (inferred) · unknown build | `3.145`<br>Prefetch · Scalar · unknown | @tpn |
| **NVIDIA Grace (ARM Neoverse-V2)** (Windows) | [`20261217-windows-arm64-7481eea2`](data/nvidia-grace-neoverse-v2/tpn/20261217-windows-arm64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | rustc 1.100.0 | `0.705` | `0.742` | `0.309`<br>NEON · static (inferred) · MSVC build | `3.458`<br>Prefetch · Scalar · MSVC | @tpn |
| **NVIDIA Grace (ARM Neoverse-V2)** (Windows) | [`20261218-windows-arm64-ca03b8cc`](data/nvidia-grace-neoverse-v2/tpn/20261218-windows-arm64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.676` | `0.676` | `0.168`<br>NEON · static (inferred) · MSVC build | `3.426`<br>Prefetch · Scalar · MSVC | @tpn |
| **NVIDIA Grace (ARM Neoverse-V2)** (Windows) | [`20261225-windows-arm64-4b9f128a`](data/nvidia-grace-neoverse-v2/tpn/20261225-windows-arm64-4b9f128a) | [`4b9f128a`](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) | RawDog JIT | `0.685` | `0.685` | `0.138`<br>NEON · static (inferred) · MSVC 19.52.37029 build | `2.870`<br>Prefetch · Scalar · MSVC 19.52.37029 | @tpn |

<!-- END LEADERBOARD -->

---

## CPU placement, frequency, cache slices, and memory telemetry

Use `--pin-cpu 5` to keep the benchmark thread on logical processor 5
on Linux or Windows. Windows also accepts a processor group, such as
`--pin-cpu 1:2`. The [Windows guide](agents/windows-x64-arm64.md)
covers HighQoS, a Windows-managed control run and an optional MHz floor.

On Linux and Windows, `hardware.json` records `l1d_cache_bytes`,
`l2_cache_bytes` and `l3_cache_bytes` for the pinned logical processor
(`cache_scope`), or package-level totals when unpinned and per-core caches
are uniform. On dual-CCD AMD 3D V-Cache processors (`7950X3D`, `7900X3D`,
`9950X3D`, `9900X3D`) where one chiplet carries `96 MiB` L3 and the other
carries `32 MiB` L3 at higher boost clocks, `hardware.json` sets
`asymmetric_l3: true` alongside `l3_min_slice_bytes`, `l3_max_slice_bytes`
and `l3_total_bytes`. Because this suite's `31K` and `100K` `Chm01` fixtures
fit inside `1 MiB` L2, pinning to the higher-clocked `32 MiB` Frequency CCD
typically lowers `31K`/`100K` lookup latency by `5–13%`, whereas pinning to
the `96 MiB` 3D V-Cache CCD speeds up multi-MiB (`> 2 MiB`) tables that spill
L2 into L3. Inspect `python3 scripts/normalize_slug.py --probe-json --pin-cpu <cpu>`
before timing to confirm which L3 slice a logical processor uses.

When unprivileged OS interfaces expose memory inventory (`Win32_PhysicalMemory`
on Windows, readable SMBIOS Type 17 / EDAC / `MemTotal` on Linux, and
`hw.memsize` / `SPMemoryDataType` on macOS), `hardware.json` also records
public-safe capacity and speed fields (`memory_total_bytes`, `memory_type`,
`memory_populated_dimms`, `memory_configured_speed_mts` and
`memory_rated_speed_mts`), omitting module serial and part numbers. If
`memory_configured_speed_mts < memory_rated_speed_mts` (for example, a
`DDR5-6000` kit trained at JEDEC `4800 MT/s` after a power cycle or CMOS
reset left XMP/EXPO disabled), `scripts/run_benchmark.py` prints a warning to
`stderr` before timing begins, and the Pages run-detail view displays both the
configured and rated transfer rates.

Each Linux and Windows driver records the CPU and reported frequency
before and after each sample, outside the timer. The arrays in
`raw/*.jsonl` follow the order of `samples_ns`. In `toolchain.json`,
`benchmark_invocations` summarizes clock ranges, missing readings
and CPU changes. If the thread moves during a clock query, the driver
records the CPU observed closest to the timed interval and marks the
frequency unavailable. A Windows pin violation stops the run.

- Linux records `linux_samples` as `[cpu_before, kHz_before, cpu_after, kHz_after]`.
  The kernel provides `scaling_cur_freq` for the observed CPU when available.
- Windows records `windows_samples` as two consecutive sets of
  `[group, cpu, current_MHz, maximum_MHz]`, first before and then after the sample.
- Zero frequency means unavailable. Equal readings cannot rule out a
  change between the two probes. Older runs without these arrays lack
  sample-level frequency evidence.

New submissions and toolchain records use schema version 2. The validator
recomputes results from nine samples and checks query counts against each
driver's repetition rules on every platform. Linux and Windows captures
also require the CPU readings and summary. Version 1 remains readable.

In `toolchain.json`, `cmake_configuration.c_compiler` and `cxx_compiler`
record the compiler IDs and versions detected by CMake. The leaderboard
uses CMake's C compiler for `C_Portable_*` lookups and shows an em dash
when older records lack it. AOT tiers keep their own compiler identities
in `compilers_and_tools`.

Both exports keep `winning_compiler` for lookup. The `hk_best_*` and
`pilot_31k_*` fields describe the fastest HashKeys and CompactPilot rows
from that same run. Each includes the ISA, native language and compiler.
`pilot_31k_tier` distinguishes native prefetch from RawDog JIT. For JIT
results the compiler field names the code generator and the native language
is empty. Unavailable fields are null in JSON and empty in CSV.

`hk_best_compiler` identifies the CMake compiler for the HashKeys entry point.
The AVX, NEON and prefetch kernels moved from C to C++ while the driver
stayed in C. Older captures can supply a sampled compiler command or an
explicit compiler selection. The Windows captures with matching `cl.exe`
commands also record the MSVC version.

For NEON HashKeys, new captures declare `neon_dispatch_protocol` as
`rawdog-calls-v1` in both `submission.json` and `toolchain.json`.
The file `raw/extra.jsonl` records `neon_rawdog_calls`, one count
per sample. The harness checks the NEON flag and counts
`UsedNeonRawDogKernel` after each timed call, excluding warmup. The
`neon_dispatch` column in new `results.csv` files is `static` for zero
generated calls, `rawdog` when every call used RawDog JIT, or `mixed` for
any combination, even within one sample. Other rows leave the column empty.

Both aggregate exports report `hk_best_dispatch` and
`hk_best_dispatch_source` for the fastest 31K NEON HashKeys result.
The source is `observed` for measured counts or `inferred` for a path
guaranteed by the archived runner, solver, patches and fixture manifest.
Unproven or disagreeing tied NEON results have `unknown` dispatch and no
source. Both fields are empty for other ISAs and missing results.

The earliest [NEON implementation](https://github.com/tpn/perfecthash/blob/7481eea259da69a99d1c79136a0c17fc491a28fa/src/PerfectHash/GraphNeon.c#L272)
has only static kernels. In the later archived
[C](https://github.com/tpn/perfecthash/blob/ca03b8ccd5edf35497c3cecf240fe3545202e1de/src/PerfectHash/GraphNeon.c#L3367-L3374)
and [C++](https://github.com/tpn/perfecthash/blob/4b9f128ae7c4578dacff03708f8b33682287d42c/src/PerfectHash/GraphNeon.cpp#L3011-L3017)
implementations, automatic dispatch takes the static branch for the
16-bit ClassicPow2 winners. These are MultiplyShiftRX cases `c01` and
`c25` and MultiplyShiftR case `c24` with both shifts equal to 16.
JIT availability alone cannot establish that generated code ran.

The runner replaces known project, build and home directories with placeholders.
If a home or mount path remains, it records `<redacted-local-path>` for
that argument or free-form command. The runner records each measured
compiler's command and the first line of its version output. Paths below
your home directory can still contain private names. Check the captured
metadata before sharing a submission.

To replace an existing run, pass `--overwrite-run` even if you specify
`--run-id`. The runner validates the new capture before replacing the old one.
If the clock check fails, inspect the raw samples in the reported staging
directory under `data/.cache/`. On a successful replacement, the runner
retains the previous capture there for recovery. Staged and previous
captures stay off the leaderboard. LLVM remains optional. If installed,
unsupported variants are skipped, and execution or parity failures stop
the run before publication.

The [DGX Spark study](studies/arm64-neon-hashkeys/README.md) compares
two revisions of the NEON solver on the GB10's Cortex-A725 and Cortex-X925
cores. The [results](studies/arm64-neon-hashkeys/summary.md) include
same-code controls and per-sample frequency readings. You can replay the
analysis on any CPU.

## What the Suite Measures & Verifies

The ABI 3 suite evaluates **40 fixed-size `Chm01` tables and 5 `CompactPilot` tables**.
HologramWorld FastRange uses 65,152 vertices for both assignment widths.
With RNG seed `0x2021050819811025` and a 4,096-attempt cap, only
`XorShiftMultiplyRX` and `MultiplyXorShiftMultiplyRX` solved this case.
The suite retains their original IDs and omits c06–c09 and c18–c21.
All other groups keep all six hashes. Replay pins the winning seeds for one attempt.
The online driver's first and last arguments select inclusive zero-based
manifest rows. They are independent of the case IDs.
Historical 48-table submissions retain their recorded dimensions. Key cases
by manifest SHA-256 and ID together. IDs c10, c11, c22 and c23 identify
different graphs in the earlier manifest. The leaderboard selects fastest
31K results per run across configurations. It does not pair tables. Compare
only matching inputs, dimensions and output contracts across revisions.
The harness verifies the Chm01 fixtures against the SHA-256 digests in the
[manifest](harness/manifest/manifest.json). CompactPilot checks that the
scalar indices form a permutation and compares each batch with those indices.

1. **Six Curated Hash Functions**:
   - `MultiplyShiftRX` (`MSRX`) · `MultiplyShiftR` (`MSR`) · `XorShiftMultiplyRX` (`XSMRX`) · `Mulshrolate2RX` (`M2RX`) · `MultiplyXorShiftMultiplyRX` (`MXSMRX`) · `Mulshrolate4RX` (`M4RX`) + `CompactPilot` (`~2.6 bits/key` MPHF).
2. **Execution Tiers**:
   - **Ahead-of-Time (AOT)**: Header-inlined C++17 (`AOT_CPP_Native_Scalar`, `AOT_CPP_Native_Batch`, `AOT_CPP_Portable_Scalar`, `AOT_CPP_Portable_Batch`, `AOT_CPP_Native_ScalarStore`), C11 DSO (`AOT_C_Shared`), and optional Rust `#[inline]` (`AOT_Rust_Inline`).
   - **Online `< 60 µs` JIT**: Dependency-free `RawDog` machine-code JIT (`RawDog_SIMD` `x4`/`x8`/`x16` verified for real NEON/AVX2/AVX-512 vector emission via [`harness/meta.c`](harness/meta.c), plus `RawDog_Emitted_Scalar_Batch` and `RawDog_Scalar_API`) and optional `LLVM` MCJIT (`LLVM_MCJIT_Batch`, `LLVM_MCJIT_Scalar`).
   - **Pure Vectorized Key-Hashing (`HashKeys`)**: Direct `GraphHashKeys16` / `GraphHashKeys` SIMD vertex-pair generation (`NEON`, `AVX2`, `AVX-512`), isolating pure ALU/multiply SIMD pipe throughput (`> 12–23+ Gkeys/s`).
3. **Methodology**:
   - Single-threaded execution (`9` timed samples of `8` full passes = `248,128` queries/sample at `N = 31,016`, reporting median, `Q1`, `Q3`, and minimum `ns/key` after warmup), with **100% per-key output verification** against reference index arrays.

---

## Preview the site

Run `python3 scripts/build_pages_site.py` and open `_site/index.html` or
serve `_site/` with a static web server. The build reads `data/leaderboard.json`,
copies the saved notebook exports from `companions/` and checks local links
and figure payloads. Benchmark submissions update the leaderboard on merge.
The two paper companions preserve the results from their respective notebooks.

## Repository Layout

```text
perfecthash-benchmarks/
├── AGENTS.md                        # Concise root agent playbook
├── agents/                          # Modular per-OS/CPU setup & pinning guides (token-friendly!)
│   ├── macos-apple-silicon.md       # macOS M1–M5 (Base / Pro / Max / Ultra)
│   ├── linux-x86_64.md              # Linux AMD Zen & Intel Core / Xeon
│   ├── linux-arm64.md               # Linux/WSL2 ARM64 (Grace, GB10, Graviton, BCM2712, Orin)
│   ├── windows-x64-arm64.md         # Windows 11 x64 & ARM64 (Core, Ryzen, Snapdragon X, Grace)
│   └── submission-and-privacy.md    # Directory schema, privacy scrubbing, & PR checklist
├── companions/                      # Interactive CPU and GPU paper exports
├── pages/                           # Leaderboard template and shared stylesheet
├── harness/                         # C++17 / C11 / Rust / RawDog / LLVM / HashKeys drivers + SHA-256 manifest
├── studies/                         # Paired measurements and analysis outside the leaderboard
├── scripts/                         # Turnkey runner, slug normalizer, privacy validator, & leaderboard builder
├── data-wasm/                       # Browser runs and separately rebuilt snapshots, when present
└── data/
    └── <platform-slug>/             # e.g. apple-m1, apple-m4-max, amd-threadripper-pro-7975wx
        └── <github-username>/       # e.g. tpn
            └── <YYYYMMDD-os-arch>/  # submission.json, hardware.json, results.csv, raw/*.jsonl
```

## License

The repository uses the [Apache License 2.0](LICENSE). The
[Paper 1 CPU companion](companions/paper1-cpu.html) retains the source
notebook’s BSD 3-Clause license, included in the HTML file.
