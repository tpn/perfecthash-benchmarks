# Windows 11 (`x64` & `ARM64`) — Agent Guide

Use this guide on native Windows 11 `x64` (Intel Core / Xeon, AMD Ryzen / Threadripper) and Windows 11 `ARM64` (Qualcomm Snapdragon X Elite / Plus, NVIDIA Grace Windows ARM64).

---

## 1. Prerequisites

Run from a **Developer PowerShell / `vcvarsall.bat` x64 or arm64** prompt with:

1. **Visual Studio 2022+ Build Tools (`Desktop development with C++`)** including:
   - MSVC `cl.exe`
   - **C++ Clang Compiler for Windows (`clang` / `clang++`)** — used by `harness/aot/build.py` for `-O3 -march=native` / `-mcpu=native` specialization
   - CMake & Ninja
2. **Git & Python 3.10+**:
   ```powershell
   winget install --id Git.Git -e
   winget install --id Python.Python.3.12 -e
   winget install --id Kitware.CMake -e
   winget install --id Ninja-build.Ninja -e
   ```
3. **Optional — Rust (`rustc`) & LLVM**:
   ```powershell
   winget install --id Rustlang.Rustup -e
   winget install --id LLVM.LLVM -e
   ```

Ensure `cl.exe`, `clang++.exe`, `cmake.exe`, `ninja.exe`, and `python.exe` are on `PATH` (enter the native `x64` or `arm64` Visual Studio Developer Command Prompt; avoid `x86` or emulated x64-on-ARM64 prompts). If your shell loads Visual Studio 2026 MSVC headers (`14.50+`) alongside an older LLVM or VS 2022 `clang++` (`< 22`) and `build.py` hits `error STL1000: Unexpected compiler version`, run AOT under matching VS 2022 `INCLUDE`/`LIB` paths or set `CXX="clang++ -D_ALLOW_COMPILER_AND_STL_VERSION_MISMATCH"`, and pass `--extra-cmake-arg=-DCMAKE_C_COMPILER=cl --extra-cmake-arg=-DCMAKE_CXX_COMPILER=cl` so CMake builds the core library with `cl.exe`.

Verify native architecture in Python:

```powershell
python -c "import platform; print(platform.system(), platform.machine())"
```

On Windows ARM64 laptops (Snapdragon X), confirm this prints `Windows ARM64` (not `AMD64` under Prism emulation!).

---

## 2. Choose a CPU and check the reported clock

Plug into AC power and let other CPU-intensive work finish. Check the
active power plan with `powercfg /getactivescheme` and keep Windows Power
Mode consistent between runs. Prefer Best Performance for peak throughput.
Use the same logical processor for both sides of a comparison. On hybrid
machines choose the intended core type and give different core types
distinct platform slugs.

Before running a full capture, preview the detected core caches and RAM transfer
rate for your target pin:

```powershell
python scripts/normalize_slug.py --probe-json --pin-cpu 0:2
```

On asymmetric dual-CCD AMD 3D V-Cache (`X3D`) processors (`7950X3D`, `7900X3D`,
`9950X3D`, `9900X3D`), `--probe-json` sets `asymmetric_l3: true` with
`l3_min_slice_bytes` (`32 MiB` Frequency CCD) and `l3_max_slice_bytes`
(`96 MiB` 3D V-Cache CCD), and `l3_cache_bytes` reports the slice attached to
the requested `--pin-cpu` (for example, `0:10` on a `96 MiB` V-Cache core vs
`0:26` on a `32 MiB` Frequency core). The higher-clocked `32 MiB` Frequency CCD
wins on the suite's L1/L2-resident `31K` and `100K` fixtures, whereas the
`96 MiB` 3D V-Cache CCD wins once table working sets spill L2 (`> 2 MiB`).

Windows also queries `Win32_PhysicalMemory` for `memory_configured_speed_mts`
and `memory_rated_speed_mts` without recording module serial or part numbers.
When `memory_configured_speed_mts < memory_rated_speed_mts` (for example,
`4800` vs `6000` MT/s after a power cycle or CMOS reset left XMP/EXPO disabled
in BIOS), `run_benchmark.py` prints a warning before timing; alert the user
before publishing a baseline run.

```powershell
python scripts/run_benchmark.py --github-user <github-username> --pin-cpu 2
```

* `--pin-cpu 2` selects processor 2 in group 0. Use `--pin-cpu 1:2` for processor
  2 in group 1. Each native driver [pins its measurement thread](https://learn.microsoft.com/en-us/windows/win32/api/processtopologyapi/nf-processtopologyapi-setthreadgroupaffinity)
  and checks the actual group and processor at both ends of every timed
  sample. Invalid targets, rejected requests or a pin mismatch stop the run.
  Without a pin, Windows chooses placement and the runner reports any observed
  changes.
* The runner requests [HighQoS](https://learn.microsoft.com/en-us/windows/win32/procthread/quality-of-service)
  on each native timing process and its measurement thread by default.
  `--windows-qos default` leaves the Windows policy alone for a control run.
  Neither option changes the power plan or fixes the hardware frequency.
* Optionally set a floor such as `--windows-min-mhz 2500` after inspecting a
  run on that CPU. A missing or lower reading stops the run before generating
  results and leaves the raw files in the reported staging directory for
  diagnosis. Without a floor the runner warns about missing, changing
  or below-maximum readings and retains every sample.

In `toolchain.json`, check `benchmark_invocations.windows_cpu` for the QoS
request, observed CPUs, reported MHz range and counts of changes and missing
readings. Inspect `raw/*.jsonl` to match `windows_samples` with `samples_ns` in
the same order. Each entry contains the group, CPU, current MHz and maximum
MHz before the sample, followed by the same four values after it. Zero MHz
means unavailable. On multi-group systems the driver requests power records
for the observed processor group via `NtPowerInformation` with
`ProcessorInformationEx`. If the query is unavailable it leaves the MHz
readings unknown. The probes are outside the timers and bracket the entire
sample, including all passes. They exclude compilation and warmups.
[Windows clock reports](https://learn.microsoft.com/en-us/windows/win32/power/processor-power-information-str)
can lag a transition. Matching endpoints cannot establish a constant clock
throughout a sample. Compare only runs with similar CPU placement and clocks.

Then validate and submit your PR per [`agents/submission-and-privacy.md`](submission-and-privacy.md).
