# PerfectHash Benchmarks (`perfecthash-benchmarks`)

Reproducible, bit-verified CPU lookup and Speed-of-Light (SOL) benchmarks + community leaderboard for [**PerfectHash**](https://github.com/tpn/perfecthash) across **Apple Silicon (`M1`–`M5`)**, **x86_64 (`AVX2` / `AVX-512`)**, and **ARM64 (`NEON` / `SVE2`)**.

**[View the leaderboard](https://tpn.github.io/perfecthash-benchmarks/)** ·
**[Paper 1 · CPU explorers](https://tpn.github.io/perfecthash-benchmarks/companions/paper1-cpu.html)** ·
**[Paper 2 · GPU explorers](https://tpn.github.io/perfecthash-benchmarks/companions/paper2-gpu.html)**

The interactive paper companions open directly in your browser. They load a
pinned version of Plotly over HTTPS and need no Python or Jupyter installation.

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
| 1 | **[AMD EPYC 9575F](data/amd-epyc-9575f/tpn/20261218-linux-x86_64-ca03b8cc)** | Linux (`x86_64`) | **`0.417`** | **`2.40`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.417` (27 µs) | `0.041` (`24.18`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 2 | **[Intel Core i9-14900K](data/intel-core-i9-14900k/tpn/20261218-windows-x86_64-ca03b8cc)** | Windows (`x86_64`) | **`0.444`** | **`2.25`** | `MultiplyXorShiftMultiplyRX` · `AOT_CPP_Native_Scalar` (Clang 22.1.3) | `1.072` (54 µs) | `0.285` (`3.51`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 3 | **[Apple M1](data/apple-m1/tpn/20261218-macos-arm64-ca03b8cc)** | macOS (`arm64`) | **`0.472`** | **`2.12`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.472` (18 µs) | `0.106` (`9.42`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 4 | **[ARM Cortex-X925 (DGX Spark GB10)](data/arm-cortex-x925-gb10/tpn/20261218-linux-aarch64-ca03b8cc)** | Linux (`aarch64`) | **`0.514`** | **`1.94`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.514` (31 µs) | `0.092` (`10.88`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 5 | **[Intel Xeon Platinum 8570](data/intel-xeon-platinum-8570/tpn/20261218-linux-x86_64-ca03b8cc)** | Linux (`x86_64`) | **`0.591`** | **`1.69`** | `XorShiftMultiplyRX` · `AOT_Rust_Inline` (rustc 1.87.0) | `0.624` (36 µs) | `0.122` (`8.18`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 6 | **[Intel Xeon Platinum 8568CXL](data/intel-xeon-platinum-8568cxl/tpn/20261218-linux-x86_64-ca03b8cc)** | Linux (`x86_64`) | **`0.620`** | **`1.61`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.620` (39 µs) | `0.118` (`8.48`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 7 | **[Intel Xeon 6980P](data/intel-xeon-6980p/tpn/20261218-linux-x86_64-ca03b8cc)** | Linux (`x86_64`) | **`0.640`** | **`1.56`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.640` (74 µs) | `0.139` (`7.19`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 8 | **[NVIDIA Grace (ARM Neoverse-V2)](data/nvidia-grace-neoverse-v2/tpn/20261218-wsl2-aarch64-ca03b8cc)** | WSL2 (`aarch64`) | **`0.676`** | **`1.48`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.676` (93 µs) | `0.165` (`6.05`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 9 | **[NVIDIA Grace (ARM Neoverse-V2)](data/nvidia-grace-neoverse-v2/tpn/20261218-windows-arm64-ca03b8cc)** | Windows (`arm64`) | **`0.676`** | **`1.48`** | `MultiplyShiftRX` · `RawDog_SIMD` (RawDog JIT) | `0.676` (566 µs) | `0.168` (`5.94`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 10 | **[AMD Ryzen Threadripper PRO 7975WX](data/amd-threadripper-pro-7975wx/tpn/20261218-windows-x86_64-ca03b8cc)** | Windows (`x86_64`) | **`0.679`** | **`1.47`** | `MultiplyXorShiftMultiplyRX` · `RawDog_SIMD` (RawDog JIT) | `0.679` (125 µs) | `0.074` (`13.52`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 11 | **[NVIDIA Grace (ARM Neoverse-V2)](data/nvidia-grace-neoverse-v2/tpn/20261218-linux-aarch64-ca03b8cc)** | Linux (`aarch64`) | **`0.682`** | **`1.47`** | `MultiplyShiftR` · `RawDog_SIMD` (RawDog JIT) | `0.682` (70 µs) | `0.159` (`6.28`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 12 | **[AMD Ryzen Threadripper PRO 7975WX](data/amd-threadripper-pro-7975wx/tpn/20261218-linux-x86_64-ca03b8cc)** | Linux (`x86_64`) | **`0.726`** | **`1.38`** | `MultiplyXorShiftMultiplyRX` · `RawDog_SIMD` (RawDog JIT) | `0.726` (49 µs) | `0.084` (`11.91`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 13 | **[Intel Xeon W-2275](data/intel-xeon-w-2275/tpn/20261217-linux-x86_64-7481eea2)** | Linux (`x86_64`) | **`0.831`** | **`1.20`** | `MultiplyShiftRX` · `AOT_CPP_Portable_Batch` (GCC 15.2.0) | `0.939` (28 µs) | `0.186` (`5.37`) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 14 | **[AMD EPYC 9754](data/amd-epyc-9754/tpn/20261218-linux-x86_64-ca03b8cc)** | Linux (`x86_64`) | **`1.065`** | **`0.94`** | `MultiplyXorShiftMultiplyRX` · `RawDog_SIMD` (RawDog JIT) | `1.065` (128 µs) | `0.122` (`8.22`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 15 | **[ARM Cortex-A725 (DGX Spark GB10)](data/arm-cortex-a725-gb10/tpn/20261218-linux-aarch64-ca03b8cc)** | Linux (`aarch64`) | **`1.215`** | **`0.82`** | `MultiplyXorShiftMultiplyRX` · `RawDog_SIMD` (RawDog JIT) | `1.215` (73 µs) | `0.316` (`3.17`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 16 | **[Intel Xeon E5-2698 v4](data/intel-xeon-e5-2698-v4/tpn/20261217-linux-x86_64-7481eea2)** | Linux (`x86_64`) | **`1.592`** | **`0.63`** | `MultiplyShiftRX` · `AOT_CPP_Native_Scalar` (GCC 14.2.0) | `1.956` (54 µs) | `0.453` (`2.21`) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | [@tpn](https://github.com/tpn) |
| 17 | **[Broadcom BCM2712 (ARM Cortex-A76)](data/arm-cortex-a76-bcm2712/tpn/20261218-linux-aarch64-ca03b8cc)** | Linux (`aarch64`) | **`2.153`** | **`0.46`** | `MultiplyShiftRX` · `AOT_Rust_Inline` (rustc 1.63.0) | — | — | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |
| 18 | **[NVIDIA Jetson Orin Nano (ARM Cortex-A78AE)](data/arm-cortex-a78ae-orin/tpn/20261218-linux-aarch64-ca03b8cc)** | Linux (`aarch64`) | **`2.799`** | **`0.36`** | `MultiplyShiftRX` · `AOT_CPP_Portable_Scalar` (GCC 13.3.0) | `2.871` (130 µs) | `0.691` (`1.45`) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | [@tpn](https://github.com/tpn) |

### 2. All 6 Curated Hash Functions (`31K` Lookup, `ns/key` — Lower Is Faster)

| CPU / Platform (`OS`) | `MSRX` | `MSR` | `XSMRX` | `M2RX` | `MXSMRX` | `M4RX` | `CompactPilot` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **AMD EPYC 9575F** (Linux) | **`0.417`** | `0.419` | `0.423` | `0.429` | `0.440` | `0.446` | `1.322` |
| **Intel Core i9-14900K** (Windows) | `0.669` | `0.854` | `0.821` | `1.132` | **`0.444`** | `0.489` | `3.261` |
| **Apple M1** (macOS) | **`0.472`** | `0.494` | `0.517` | `0.529` | `0.558` | `0.571` | `2.852` |
| **ARM Cortex-X925 (DGX Spark GB10)** (Linux) | **`0.514`** | `0.515` | `0.528` | `0.526` | `0.528` | `0.535` | `2.558` |
| **Intel Xeon Platinum 8570** (Linux) | `0.624` | `0.632` | **`0.591`** | `0.660` | `0.596` | `0.628` | `2.161` |
| **Intel Xeon Platinum 8568CXL** (Linux) | **`0.620`** | `0.658` | `0.680` | `0.712` | `0.797` | `0.819` | `2.155` |
| **Intel Xeon 6980P** (Linux) | **`0.640`** | `0.679` | `0.701` | `0.730` | `0.819` | `0.839` | `2.029` |
| **NVIDIA Grace (ARM Neoverse-V2)** (WSL2) | **`0.676`** | `0.684` | `0.715` | `0.704` | `0.723` | `0.761` | `3.145` |
| **NVIDIA Grace (ARM Neoverse-V2)** (Windows) | **`0.676`** | `0.681` | `0.711` | `0.708` | `0.730` | `0.751` | `3.426` |
| **AMD Ryzen Threadripper PRO 7975WX** (Windows) | `0.686` | `0.703` | `0.709` | `0.706` | **`0.679`** | `0.709` | `1.259` |
| **NVIDIA Grace (ARM Neoverse-V2)** (Linux) | `0.686` | **`0.682`** | `0.710` | `0.711` | `0.730` | `0.752` | `3.155` |
| **AMD Ryzen Threadripper PRO 7975WX** (Linux) | `0.746` | `0.753` | `0.753` | `0.736` | **`0.726`** | `0.756` | `1.502` |
| **Intel Xeon W-2275** (Linux) | **`0.831`** | `0.832` | `0.991` | `0.975` | `1.136` | `1.077` | `2.533` |
| **AMD EPYC 9754** (Linux) | `1.095` | `1.098` | `1.097` | `1.098` | **`1.065`** | `1.101` | `2.104` |
| **ARM Cortex-A725 (DGX Spark GB10)** (Linux) | `1.241` | `1.239` | `1.248` | `1.254` | **`1.215`** | `1.261` | `4.757` |
| **Intel Xeon E5-2698 v4** (Linux) | **`1.592`** | `1.598` | `2.020` | `1.762` | `2.390` | `2.082` | `4.883` |
| **Broadcom BCM2712 (ARM Cortex-A76)** (Linux) | **`2.153`** | `2.167` | `2.195` | `2.494` | `2.877` | `2.972` | `10.610` |
| **NVIDIA Jetson Orin Nano (ARM Cortex-A78AE)** (Linux) | **`2.799`** | `2.807` | `3.109` | `3.133` | `3.211` | `3.335` | `9.407` |

### 3. Online `< 60 µs` JIT Only (`RawDog` SIMD / `LLVM` MCJIT, `ns/key`)

| CPU / Platform (`OS`) | `MSRX` | `MSR` | `XSMRX` | `M2RX` | `MXSMRX` | `M4RX` | Warm Compile |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **AMD EPYC 9575F** (Linux) | **`0.417`** | `0.419` | `0.423` | `0.429` | `0.440` | `0.446` | `27.0 µs` |
| **Apple M1** (macOS) | **`0.472`** | `0.494` | `0.517` | `0.529` | `0.558` | `0.571` | `17.8 µs` |
| **ARM Cortex-X925 (DGX Spark GB10)** (Linux) | **`0.514`** | `0.515` | `0.528` | `0.526` | `0.528` | `0.535` | `31.2 µs` |
| **Intel Xeon Platinum 8568CXL** (Linux) | **`0.620`** | `0.658` | `0.680` | `0.712` | `0.797` | `0.819` | `38.8 µs` |
| **Intel Xeon Platinum 8570** (Linux) | **`0.624`** | `0.660` | `0.680` | `0.714` | `0.800` | `0.822` | `36.4 µs` |
| **Intel Xeon 6980P** (Linux) | **`0.640`** | `0.679` | `0.701` | `0.730` | `0.819` | `0.839` | `73.7 µs` |
| **NVIDIA Grace (ARM Neoverse-V2)** (WSL2) | **`0.676`** | `0.684` | `0.715` | `0.704` | `0.723` | `0.761` | `92.6 µs` |
| **NVIDIA Grace (ARM Neoverse-V2)** (Windows) | **`0.676`** | `0.681` | `0.711` | `0.708` | `0.730` | `0.751` | `565.5 µs` |
| **AMD Ryzen Threadripper PRO 7975WX** (Windows) | `0.698` | `0.703` | `0.709` | `0.706` | **`0.679`** | `0.709` | `125.3 µs` |
| **NVIDIA Grace (ARM Neoverse-V2)** (Linux) | `0.686` | **`0.682`** | `0.710` | `0.711` | `0.730` | `0.752` | `70.0 µs` |
| **AMD Ryzen Threadripper PRO 7975WX** (Linux) | `0.746` | `0.753` | `0.753` | `0.751` | **`0.726`** | `0.756` | `48.9 µs` |
| **Intel Xeon W-2275** (Linux) | **`0.939`** | `0.993` | `0.991` | `1.018` | `1.136` | `1.121` | `28.1 µs` |
| **AMD EPYC 9754** (Linux) | `1.095` | `1.098` | `1.097` | `1.098` | **`1.065`** | `1.101` | `128.1 µs` |
| **Intel Core i9-14900K** (Windows) | **`1.072`** | `1.180` | `1.167` | `1.182` | `1.159` | `1.204` | `54.4 µs` |
| **ARM Cortex-A725 (DGX Spark GB10)** (Linux) | `1.241` | `1.239` | `1.248` | `1.254` | **`1.215`** | `1.261` | `73.0 µs` |
| **Intel Xeon E5-2698 v4** (Linux) | **`1.956`** | `2.086` | `2.122` | `2.164` | `2.390` | `2.341` | `54.2 µs` |
| **NVIDIA Jetson Orin Nano (ARM Cortex-A78AE)** (Linux) | **`2.871`** | `2.920` | `3.109` | `3.133` | `3.211` | `3.335` | `130.1 µs` |

### 4. Longitudinal Revision & Compiler History (Platforms with Multiple Runs)

| CPU / Platform (`OS`) | Run Directory | `PerfectHash` SHA | Compiler | Best Lookup (`ns/key`) | Online JIT (`ns/key`) | SIMD `HashKeys` (`ns/key`) | By |
| :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: |
| **AMD Ryzen Threadripper PRO 7975WX** (Linux) | [`20261217-linux-x86_64-7481eea2`](data/amd-threadripper-pro-7975wx/tpn/20261217-linux-x86_64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | rustc 1.101.0 | `0.757` | `0.773` | `0.085` | @tpn |
| **AMD Ryzen Threadripper PRO 7975WX** (Linux) | [`20261218-linux-x86_64-ca03b8cc`](data/amd-threadripper-pro-7975wx/tpn/20261218-linux-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.726` | `0.726` | `0.084` | @tpn |
| **AMD Ryzen Threadripper PRO 7975WX** (Windows) | [`20261217-windows-x86_64-7481eea2`](data/amd-threadripper-pro-7975wx/tpn/20261217-windows-x86_64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | Clang 21.1.8 | `0.715` | `0.721` | `0.078` | @tpn |
| **AMD Ryzen Threadripper PRO 7975WX** (Windows) | [`20261218-windows-x86_64-ca03b8cc`](data/amd-threadripper-pro-7975wx/tpn/20261218-windows-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.679` | `0.679` | `0.074` | @tpn |
| **Apple M1** (macOS) | [`20261217-macos-arm64-7481eea2`](data/apple-m1/tpn/20261217-macos-arm64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | AppleClang 17.0.0 | `0.534` | `0.536` | `0.237` | @tpn |
| **Apple M1** (macOS) | [`20261218-macos-arm64-ca03b8cc`](data/apple-m1/tpn/20261218-macos-arm64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.472` | `0.472` | `0.106` | @tpn |
| **ARM Cortex-A725 (DGX Spark GB10)** (Linux) | [`20261217-linux-aarch64-7481eea2`](data/arm-cortex-a725-gb10/tpn/20261217-linux-aarch64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | RawDog JIT | `1.219` | `1.219` | `0.475` | @tpn |
| **ARM Cortex-A725 (DGX Spark GB10)** (Linux) | [`20261218-linux-aarch64-ca03b8cc`](data/arm-cortex-a725-gb10/tpn/20261218-linux-aarch64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `1.215` | `1.215` | `0.316` | @tpn |
| **Broadcom BCM2712 (ARM Cortex-A76)** (Linux) | [`20261217-linux-aarch64-7481eea2`](data/arm-cortex-a76-bcm2712/tpn/20261217-linux-aarch64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | GCC 13.3.0 | `2.301` | — | — | @tpn |
| **Broadcom BCM2712 (ARM Cortex-A76)** (Linux) | [`20261218-linux-aarch64-ca03b8cc`](data/arm-cortex-a76-bcm2712/tpn/20261218-linux-aarch64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | rustc 1.63.0 | `2.153` | — | — | @tpn |
| **ARM Cortex-X925 (DGX Spark GB10)** (Linux) | [`20261217-linux-aarch64-7481eea2`](data/arm-cortex-x925-gb10/tpn/20261217-linux-aarch64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | RawDog JIT | `0.563` | `0.563` | `0.166` | @tpn |
| **ARM Cortex-X925 (DGX Spark GB10)** (Linux) | [`20261218-linux-aarch64-ca03b8cc`](data/arm-cortex-x925-gb10/tpn/20261218-linux-aarch64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.514` | `0.514` | `0.092` | @tpn |
| **Intel Core i9-14900K** (Windows) | [`20261217-windows-x86_64-7481eea2`](data/intel-core-i9-14900k/tpn/20261217-windows-x86_64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | Clang 22.1.3 | `0.459` | `1.128` | `0.286` | @tpn |
| **Intel Core i9-14900K** (Windows) | [`20261218-windows-x86_64-ca03b8cc`](data/intel-core-i9-14900k/tpn/20261218-windows-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | Clang 22.1.3 | `0.444` | `1.072` | `0.285` | @tpn |
| **Intel Xeon E5-2698 v4** (Linux) | [`20261217-linux-x86_64-7481eea2`](data/intel-xeon-e5-2698-v4/tpn/20261217-linux-x86_64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | GCC 14.2.0 | `1.592` | `1.956` | `0.453` | @tpn |
| **Intel Xeon E5-2698 v4** (Linux) | [`20261218-linux-x86_64-ca03b8cc`](data/intel-xeon-e5-2698-v4/tpn/20261218-linux-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | GCC 14.2.0 | `1.661` | `1.971` | `0.468` | @tpn |
| **Intel Xeon W-2275** (Linux) | [`20261217-linux-x86_64-7481eea2`](data/intel-xeon-w-2275/tpn/20261217-linux-x86_64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | GCC 15.2.0 | `0.831` | `0.939` | `0.186` | @tpn |
| **Intel Xeon W-2275** (Linux) | [`20261218-linux-x86_64-ca03b8cc`](data/intel-xeon-w-2275/tpn/20261218-linux-x86_64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.833` | `0.833` | `0.184` | @tpn |
| **NVIDIA Grace (ARM Neoverse-V2)** (WSL2) | [`20261217-wsl2-aarch64-7481eea2`](data/nvidia-grace-neoverse-v2/tpn/20261217-wsl2-aarch64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | GCC 13.3.0 | `0.709` | `0.750` | `0.302` | @tpn |
| **NVIDIA Grace (ARM Neoverse-V2)** (WSL2) | [`20261218-wsl2-aarch64-ca03b8cc`](data/nvidia-grace-neoverse-v2/tpn/20261218-wsl2-aarch64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.676` | `0.676` | `0.165` | @tpn |
| **NVIDIA Grace (ARM Neoverse-V2)** (Windows) | [`20261217-windows-arm64-7481eea2`](data/nvidia-grace-neoverse-v2/tpn/20261217-windows-arm64-7481eea2) | [`7481eea2`](https://github.com/tpn/perfecthash/commit/7481eea259da69a99d1c79136a0c17fc491a28fa) | rustc 1.100.0 | `0.705` | `0.742` | `0.309` | @tpn |
| **NVIDIA Grace (ARM Neoverse-V2)** (Windows) | [`20261218-windows-arm64-ca03b8cc`](data/nvidia-grace-neoverse-v2/tpn/20261218-windows-arm64-ca03b8cc) | [`ca03b8cc`](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) | RawDog JIT | `0.676` | `0.676` | `0.168` | @tpn |

<!-- END LEADERBOARD -->

---

## CPU placement and frequency

Use `--pin-cpu 5` to keep the benchmark thread on logical processor 5
on Linux or Windows. Windows also accepts a processor group, such as
`--pin-cpu 1:2`. The [Windows guide](agents/windows-x64-arm64.md)
covers HighQoS, a Windows-managed control run and an optional MHz floor.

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
└── data/
    └── <platform-slug>/             # e.g. apple-m1, apple-m4-max, amd-threadripper-pro-7975wx
        └── <github-username>/       # e.g. tpn
            └── <YYYYMMDD-os-arch>/  # submission.json, hardware.json, results.csv, raw/*.jsonl
```

## License

The repository uses the [Apache License 2.0](LICENSE). The
[Paper 1 CPU companion](companions/paper1-cpu.html) retains the source
notebook’s BSD 3-Clause license, included in the HTML file.
