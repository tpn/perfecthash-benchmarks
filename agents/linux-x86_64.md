# Linux on x86_64 (AMD Zen & Intel Core / Xeon) — Agent Guide

Use this guide on bare-metal or VM/WSL2 Linux `x86_64` hosts (AMD Ryzen, Threadripper, EPYC; Intel Core, Core Ultra, Xeon).

---

## 1. Prerequisites

Check installed tools:

```bash
for cmd in git python3 cmake ninja gcc g++ rustc; do command -v "$cmd" && "$cmd" --version | head -n 1 || echo "missing: $cmd"; done
ls -d /usr/lib/llvm-* 2>/dev/null || true
```

Install missing packages:

- **Ubuntu / Debian**:
  ```bash
  sudo apt-get update
  sudo apt-get install -y build-essential cmake ninja-build python3 git util-linux
  # Optional (recommended for AOT Rust #[inline] and Online LLVM MCJIT tiers):
  sudo apt-get install -y rustc cargo llvm-18-dev
  ```
- **Fedora / RHEL / Rocky**:
  ```bash
  sudo dnf install -y gcc gcc-c++ cmake ninja-build python3 git util-linux rust cargo llvm-devel
  ```
- **Arch Linux**:
  ```bash
  sudo pacman -S --needed base-devel cmake ninja python git rust llvm
  ```

*(Note: On AMD Zen 4 / Zen 5 and Intel AVX-512 systems, installing `rustc` is strongly recommended — LLVM's vectorizer in `rustc` offloads `Index()` multiplies onto `vpmulld %zmm`, often beating GCC scalar code by 20–30%!)*

---

## 2. Single-Core Pinning & Frequency Boost Check

1. **Check CPU Idle State & Boost**:
   ```bash
   uptime
   lscpu | grep -E 'Model name|Thread|Core|Socket|MHz|boost|avx'
   ```
2. **Choose a Clean Physical Core & Check Cache / RAM Telemetry**:
   - `scripts/run_benchmark.py` automatically pins via `taskset -c` to an allowed core (default index `2` to avoid IRQ-heavy `CPU 0`).
   - Preview detected cache slices and memory rates before running:
     ```bash
     python3 scripts/normalize_slug.py --probe-json --pin-cpu 2
     ```
   - On **Intel Hybrid CPUs** (12th–15th Gen Core / Core Ultra with P-cores and E-cores), inspect `lscpu -e` (`MAXMHZ` column) and pass `--pin-cpu <p_core_id>` for the P-core run! (You may also submit a separate E-core run using `--pin-cpu <e_core_id> --platform-slug intel-core-i9-14900k-ecore`.)
   - On **asymmetric dual-CCD AMD 3D V-Cache (`X3D`) CPUs** (`7950X3D`, `7900X3D`, `9950X3D`, `9900X3D`), `--probe-json` reports `asymmetric_l3: true` with `l3_min_slice_bytes` (`32 MiB` Frequency CCD) and `l3_max_slice_bytes` (`96 MiB` 3D V-Cache CCD), and `l3_cache_bytes` reflects the slice attached to `--pin-cpu` (also visible via `grep . /sys/devices/system/cpu/cpu*/cache/index3/size`). The higher-clocked `32 MiB` CCD is faster on the suite's L1/L2-resident `31K`–`100K` fixtures, whereas the `96 MiB` V-Cache CCD wins on multi-MiB (`> 2 MiB`) tables; inspect `--probe-json --pin-cpu <id>` so your chosen CCD is deliberate and documented in `hardware.json`.
   - If `memory_configured_speed_mts` is reported below `memory_rated_speed_mts` (e.g., JEDEC `4800 MT/s` on a `DDR5-6000` kit with XMP/EXPO disabled), warn the user before recording a final submission.

---

## 3. Run, Validate, and Submit

```bash
python3 scripts/run_benchmark.py --github-user <github-username>
```

Local runs default to native tuning for both the PerfectHash libraries and AOT
code. The C Portable tiers name the implementation and can use host-specific
instructions. To replay a portable library build, add
`--extra-cmake-arg=-DPERFECTHASH_ENABLE_NATIVE_ARCH=OFF`.
A non-native `--aot-cpu` leaves library tuning off by default. To select a
specific library target, pass matching C and C++ flags through
`--extra-cmake-arg`. Compare the recorded `toolchain.json` compile commands
before attributing timing differences to a change in source.

Then validate and open your PR following [`agents/submission-and-privacy.md`](submission-and-privacy.md).
