# Linux & WSL2 on ARM64 (`aarch64`) — Agent Guide

Use this guide on Linux or WSL2 `aarch64` systems: NVIDIA Grace (`Neoverse-V2`), NVIDIA DGX Spark (`GB10` `Cortex-X925` + `Cortex-A725`), AWS Graviton (`Neoverse-N1`/`V1`/`V2`), Ampere Altra/One, Qualcomm Oryon Linux, Raspberry Pi 5 (`BCM2712 Cortex-A76`), and NVIDIA Jetson (`Cortex-A78AE`).

---

## 1. Prerequisites

- **Ubuntu / Debian**:
  ```bash
  sudo apt-get update
  sudo apt-get install -y build-essential cmake ninja-build python3 git util-linux
  # Optional (recommended when >= 16 GB RAM is available):
  sudo apt-get install -y rustc cargo llvm-18-dev
  ```
- **Fedora / Amazon Linux 2023**:
  ```bash
  sudo dnf install -y gcc gcc-c++ cmake ninja-build python3 git util-linux rust cargo llvm-devel
  ```

---

## 2. Heterogeneous ARM64 SoCs (P-Core vs. E-Core Pinning)

Many ARM64 Linux systems combine distinct core microarchitectures on one die (for example, `DGX Spark GB10` enumerates `Cortex-A725` efficiency cores on `CPU 0..4, 10..14` *ahead* of `Cortex-X925` performance cores on `CPU 5..9, 15..19`!).

Check per-core `MIDR_EL1` part numbers or `lscpu -e`:

```bash
lscpu -e
for f in /sys/devices/system/cpu/cpu*/regs/identification/midr_el1; do
  echo "$f: $(cat "$f")"
done 2>/dev/null | head -n 24
```

When a host has two distinct core types, **benchmark each core microarchitecture separately** with explicit `--pin-cpu`, `--platform-slug`, and `--cpu-name`:

```bash
# Example on GB10 (Cortex-X925 P-core vs Cortex-A725 E-core):
python3 scripts/run_benchmark.py --github-user <user> --pin-cpu 5 \
  --platform-slug arm-cortex-x925-gb10 --cpu-name "ARM Cortex-X925 (GB10)"

python3 scripts/run_benchmark.py --github-user <user> --pin-cpu 0 \
  --platform-slug arm-cortex-a725-gb10 --cpu-name "ARM Cortex-A725 (GB10)"
```

On homogeneous servers/workstations (e.g. `Grace Neoverse-V2`, `AWS Graviton4`):
- If `lscpu` only reports generic `"Neoverse-V2"`, pass a descriptive platform slug & display name if known (e.g. `--platform-slug aws-graviton4-neoverse-v2 --cpu-name "AWS Graviton4 (ARM Neoverse-V2)"` or `--platform-slug nvidia-grace-neoverse-v2 --cpu-name "NVIDIA Grace (ARM Neoverse-V2)"`).

---

## 3. Small-Memory SBCs (≤ 8 GB RAM, e.g., Raspberry Pi 5 / Jetson Nano)

Check available RAM before starting:

```bash
grep -E 'MemAvailable|SwapFree' /proc/meminfo
```

If `MemAvailable` is below `6 GB`, pass `--lookup-only --no-rust` so 10M-key solver memory allocations and heavy multi-crate `rustc` builds do not trigger OOM on an edge board:

```bash
python3 scripts/run_benchmark.py --github-user <user> --lookup-only --no-rust
```

Otherwise, run the full suite normally:

```bash
python3 scripts/run_benchmark.py --github-user <user>
```

Then validate and open your PR per [`agents/submission-and-privacy.md`](submission-and-privacy.md).
