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

Ensure `cl.exe`, `clang++.exe`, `cmake.exe`, `ninja.exe`, and `python.exe` are on `PATH` (enter the native `x64` or `arm64` Visual Studio Developer Command Prompt — **never** an `x86` or emulated x64-on-ARM64 prompt!).

Verify native architecture in Python:

```powershell
python -c "import platform; print(platform.system(), platform.machine())"
```

On Windows ARM64 laptops (Snapdragon X), confirm this prints `Windows ARM64` (not `AMD64` under Prism emulation!).

---

## 2. Power Plan & Execution

1. Plug into AC power and set Windows Power Mode to **Best Performance** / **High Performance** (`powercfg /getactivescheme`).
2. Run the suite from the repository root:

```powershell
python scripts/run_benchmark.py --github-user <github-username>
```

Then validate and submit your PR per [`agents/submission-and-privacy.md`](submission-and-privacy.md).
