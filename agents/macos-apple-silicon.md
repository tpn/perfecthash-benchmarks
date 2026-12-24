# macOS on Apple Silicon (`M1` / `M2` / `M3` / `M4` / `M5`) — Agent Guide

Apple Silicon Macs (`M1` through `M5`, including Base, Pro, Max, and Ultra variants) are first-class targets for PerfectHash: their wide decode/dispatch pipelines (`8-wide` on M1 Firestorm up to `10-wide` on M4/M5), multiple scalar integer multipliers, and huge `128–192 KiB` L1d caches allow `128 KiB` 31K-key perfect hash tables to execute **100% inside L1d**.

---

## 1. Prerequisites on macOS

Check installed tools first:

```bash
xcode-select -p
clang++ --version
python3 --version
for cmd in cmake ninja rustc brew; do command -v "$cmd" && "$cmd" --version | head -n 1 || echo "missing: $cmd"; done
```

Install any missing tools (ask user confirmation if installing Homebrew or system packages for the first time):

1. **Xcode Command Line Tools** (provides Apple `clang`/`clang++` and macOS SDK):
   ```bash
   xcode-select --install
   ```
2. **CMake & Ninja** (via Homebrew):
   ```bash
   brew install cmake ninja
   ```
3. **Optional — Rust (`AOT_Rust_Inline` tier)** *(highly recommended; takes ~30s via `rustup` or Homebrew)*:
   ```bash
   brew install rust
   # or: curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
   ```
4. **Optional — LLVM (`LLVM_MCJIT_*` comparison tier)**:
   ```bash
   brew install llvm
   ```
   `scripts/run_benchmark.py` automatically detects `/opt/homebrew/opt/llvm` (`brew --prefix llvm`). Keep Apple's default `/usr/bin/clang++` as `CC`/`CXX` for AOT builds (`-mcpu=native` works out of the box on modern Xcode Clang; if an older Xcode Clang rejects `-mcpu=native` on brand-new M4/M5 silicon, export `CC="$(brew --prefix llvm)/bin/clang"` and `CXX="$(brew --prefix llvm)/bin/clang++"`).

---

## 2. Pre-Flight System & Power Check (Important!)

Before timing:

1. **Verify AC Power & Power Mode**:
   ```bash
   pmset -g
   ```
    Ensure `LowPowerMode` is `0` (if on battery or Low Power Mode, warn the user — macOS Low Power Mode caps P-core clocks dramatically!). On Max/Ultra MacBook Pros, High Power Mode is ideal if enabled.
2. **Inspect Apple Silicon Chip & P/E Core Topology**:
   ```bash
   sysctl -n machdep.cpu.brand_string
   sysctl hw.physicalcpu hw.perflevel0.physicalcpu hw.perflevel1.physicalcpu hw.perflevel0.l1dcachesize hw.perflevel0.l2cachesize
   ```
   macOS automatically schedules single-threaded foreground compute workloads with default `QOS_CLASS_USER_INITIATED` / `DEFAULT` onto **Performance cores (`perflevel0`)** as long as the machine is idle. Check `uptime` to verify the 1-minute load average is low (`< 1.5`) before starting.

---

## 3. Running the Benchmark

```bash
python3 scripts/run_benchmark.py --github-user <github-username>
```

- Auto-detected slugs follow `apple-m1`, `apple-m1-pro`, `apple-m1-max`, `apple-m1-ultra`, `apple-m2`, `apple-m3-max`, `apple-m4-pro`, `apple-m4-max`, `apple-m5`, `apple-m5-max`, `apple-m5-ultra`, etc.
- Verify the detected slug first with:
  ```bash
  python3 scripts/normalize_slug.py --probe-json
  ```
  If a brand-new chip reports a generic brand string, pass `--platform-slug apple-m5-max --cpu-name "Apple M5 Max"` explicitly.

---

## 4. Expected Runtime & Sanity Check

- The archived full build + 48-case AOT + Online `RawDog` NEON SIMD + `LLVM` MCJIT + SIMD `HashKeys` + `CompactPilot` took **~3–5 minutes** on M1–M5. The current suite has 40 CHM cases.
- On a 2020 `Apple M1` (`3.20 GHz`), `31K` 16-bit lookup reaches **`~0.52–0.54 ns/key` (`~1.87–1.91 Gkeys/s`)** in AOT and **`~0.54 ns/key`** in `< 20 µs` online `RawDog` NEON SIMD. Newer `M2` / `M3` / `M4` / `M5` P-cores (`3.5–4.5+ GHz`, wider frontends, `192 KiB` L1d) should push well below `0.45 ns/key` (`> 2.2–2.8+ Gkeys/s`)!
- Proceed to [`agents/submission-and-privacy.md`](submission-and-privacy.md) to validate and open the PR.
