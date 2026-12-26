# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Check optional LLVM build and execution decisions through the runner."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import run_benchmark as runner  # noqa: E402

RAW = '{"tier":"RawDog_SIMD","status":"ok"}\n'
UNSUPPORTED = '{"tier":"LLVM_MCJIT_Batch","status":"unsupported"}\n'


class ReachedResults(Exception):
    """Stop after the runner writes toolchain.json."""


class OnlineRunnerTests(unittest.TestCase):
    def test_tool_version_keeps_unrelated_lines(self):
        output = "Example compiler 1.2\nInstalledDir: /" + "home/Example User/bin\nTarget: arm64"
        with patch.object(subprocess, "check_output", return_value=output):
            self.assertEqual(runner.probe_tool_version(["cc"], []), "Example compiler 1.2")
            self.assertEqual(runner.probe_tool_version(["cc"], [], multiline=True),
                             "Example compiler 1.2\n<redacted-local-path>\nTarget: arm64")

    def run_online(self, *, build_status=0, parity_failure=False, release=False, lookup_only=False,
                   extra_args=(), native="ON", compilers="MSVC 19.44\nClang 18.1\n"):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        lib = "bin/Release/PerfectHashLLVM.dll" if release else "lib/libPerfectHashLLVM.so"
        target = root / ".cache/build-ph" / lib
        folder = target.parent
        paths = [folder / "online", folder / "extra", folder / "PerfectHashOnline", target]
        for name, content in (
            ("harness/manifest/manifest.json", "[]"),
            (".cache/build-aot/build.json", json.dumps({"units": {
                "C": {"compiler": "AOT C"}, "Native": {"compiler": "AOT C++"}}})),
            (".cache/build-ph/benchmark-compilers.txt", "stale C\nstale C++\n"),
            (".cache/build-ph/benchmark-targets.txt", "\n".join(map(str, paths)) + "\n"),
            (".cache/build-ph/bin/online", "stale"),
            (".cache/build-ph/bin/extra", "stale"),
            (".cache/build-ph/lib/libPerfectHashLLVM.so", ""),
            (".cache/build-ph/bin/Release/PerfectHashLLVM.dll", ""),
            ("data/sample/tester/demo/submission.json", "previous"),
            ("data/sample/tester/demo/raw/online.jsonl", "previous measurements"),
        ):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        (root / "harness/extra").mkdir()
        hw = dict(cpu_model="sample", platform_slug="sample", os="Linux", arch="x86_64")
        meta = dict(git_commit="a" * 40, git_short_commit="a" * 8)
        argv = ["run.py", "--github-user", "tester", "--run-id", "demo", "--overwrite-run"]

        argv.extend(extra_args)
        if lookup_only:
            argv.append("--lookup-only")

        summary = dict(observed_cpus=[], missing_khz_readings=0, min_khz=1, max_khz=1,
                       missing_mhz_readings=0, below_max_readings=0, min_mhz=1, max_mhz=1)

        def build(cmd, **kwargs):
            if cmd[-1] == "online" and compilers:
                (root / ".cache/build-ph/benchmark-compilers.txt").write_text(compilers)
            if any(str(a).endswith("prepare_fixtures.py") for a in cmd):
                self.assertEqual(kwargs["env"]["PH_BENCH_PERFECTHASH_COMMIT"], meta["git_commit"])
            return subprocess.CompletedProcess(cmd, build_status if cmd[-1] == "PerfectHashLLVM" else 0)

        extra_calls = []

        def output(cmd, **kwargs):
            if cmd[-1] == "raw":
                self.assertIn(str(paths[0]), cmd)
                return RAW
            if cmd[-1] == "llvm":
                self.assertEqual(build_status, 0, "stale LLVM library invoked")
                for key in ("PATH", "DYLD_LIBRARY_PATH", "LD_LIBRARY_PATH"):
                    self.assertEqual(kwargs["env"][key].split(os.pathsep)[0], str(target.parent))
                if parity_failure:
                    raise subprocess.CalledProcessError(1, cmd, stderr="parity failure")
                return UNSUPPORTED
            if len(cmd) > 1 and cmd[-2] in ("bench", "lookup"):
                extra_calls.append((cmd[-3], cmd[-2]))
            return ""

        with (patch.object(runner, "ROOT", root), patch.object(sys, "argv", argv),
              patch.object(sys, "stderr", io.StringIO()),
              patch.dict(os.environ, CMAKE_TOOLCHAIN_FILE=""),
              patch.object(runner, "detect_hardware", return_value=hw),
              patch.object(runner, "stage_perfecthash_source", return_value=(root / "src", meta)),
              patch.object(runner, "discover_llvm_cmake_dir", return_value="llvm"),
              patch.object(runner, "linux_summary", return_value=summary),
              patch.object(runner, "windows_summary", return_value=summary),
              patch.object(runner, "assemble_results", side_effect=ReachedResults),
              patch.object(subprocess, "run", side_effect=build) as builds,
              patch.object(subprocess, "check_output", side_effect=output)):
            with self.assertRaises(subprocess.CalledProcessError if parity_failure else ReachedResults) as caught:
                runner.main()
        configure = builds.call_args_list[0].args[0]
        options = [a for a in configure if a.startswith("-DPERFECTHASH_ENABLE_NATIVE_ARCH=")]
        self.assertEqual(options[-1], f"-DPERFECTHASH_ENABLE_NATIVE_ARCH={native}")
        requested = any(call.args[0][-1] == "PerfectHashLLVM" for call in builds.call_args_list)
        self.assertEqual(requested, not lookup_only)
        previous = root / "data/sample/tester/demo"
        self.assertEqual((previous / "submission.json").read_text(), "previous")
        self.assertEqual((previous / "raw/online.jsonl").read_text(), "previous measurements")
        if not parity_failure:
            self.assertEqual(extra_calls, [(str(paths[1]), "lookup" if lookup_only else "bench")])
            toolchain, = (root / "data/.cache").rglob("toolchain.json")
            tc = json.loads(toolchain.read_text())
            cmake = tc["cmake_configuration"]
            expected = ("MSVC 19.44", "Clang 18.1") if compilers and len(compilers.splitlines()) == 2 else (None, None)
            self.assertEqual((cmake["c_compiler"], cmake["cxx_compiler"]), expected)
            self.assertEqual(tc["compilers_and_tools"]["c_compiler"], "AOT C")
            self.assertEqual(tc["compilers_and_tools"]["cxx_compiler"], "AOT C++")
        if lookup_only:
            self.assertFalse(list((root / "data/.cache").rglob("online.jsonl")))
        elif parity_failure:
            self.assertEqual(caught.exception.stderr, "parity failure")
        else:
            trace, = (root / "data/.cache").rglob("online.jsonl")
            return trace.read_text()

    def test_missing_or_truncated_cmake_compilers(self):
        for compilers in (None, "only one line"):
            with self.subTest(compilers=compilers):
                self.run_online(compilers=compilers)

    def test_fresh_cpu_selection(self):
        with tempfile.TemporaryDirectory() as path:
            build = Path(path)
            cache = build / "CMakeCache.txt"
            cache.write_text("CMAKE_C_FLAGS:STRING=-march=x86-64")
            commands = build / "compile_commands.json"
            commands.write_text("stale")
            system = build / "CMakeFiles/3.20/CMakeSystem.cmake"
            system.parent.mkdir(parents=True)
            system.write_text('include("old-toolchain.cmake")')
            with patch.object(subprocess, "run") as run:
                runner.configure_library(build, ["cmake"])
            run.assert_called_once_with(["cmake"], check=True)
            self.assertFalse(cache.exists())
            self.assertFalse(commands.exists())
            self.assertFalse(system.exists())

    def test_environment_toolchain(self):
        with patch.dict(os.environ, CMAKE_TOOLCHAIN_FILE="cross.cmake"):
            self.assertEqual(runner.native_arch_default(dict(os="Linux", arch="x86_64"), "native", []), "OFF")

    def test_wsl_native_default(self):
        with patch.dict(os.environ, CMAKE_TOOLCHAIN_FILE=""):
            self.assertEqual(runner.native_arch_default(dict(os="WSL2", arch="x86_64"), "native", []), "ON")

    def test_portable_overrides(self):
        for args in (("--aot-cpu", "x86-64"), ("--extra-cmake-arg=-DCMAKE_TOOLCHAIN_FILE=cross.cmake",),
                     ("--extra-cmake-arg=-DPERFECTHASH_ENABLE_NATIVE_ARCH=OFF",)):
            with self.subTest(args=args):
                self.run_online(extra_args=args, native="OFF")
        for system, arch in (("Linux", "aarch64"), ("Windows", "amd64"), ("macOS", "arm64")):
            self.assertEqual(runner.native_arch_default(dict(os=system, arch=arch), "native", []), "OFF")

    def test_compile_samples_follow_driver_links(self):
        core = "PerfectHashOnlineCoreStatic"
        online = core if os.name == "nt" else "PerfectHashOnline"
        commands = [
            {"file": "src/" + name, "command": f"cc -o CMakeFiles/{target}.dir/{name}.o -c {name}"}
            for target in ("PerfectHash", core, "PerfectHashOnline")
            for name in ("GraphImpl3.c", "GraphImpl3.cpp", "PilotMphf.c", "PilotMphf.cpp", "PerfectHashOnlineJit.c")
        ]
        with tempfile.TemporaryDirectory() as directory:
            build = Path(directory)
            (build / "compile_commands.json").write_text(json.dumps(commands))
            samples = runner.extract_cmake_compile_samples(build, [])
        for name in ("GraphImpl3.c", "GraphImpl3.cpp", "PilotMphf.c", "PilotMphf.cpp"):
            self.assertIn(f"{core}.dir/", samples[name])
        self.assertIn(f"{online}.dir/", samples["PerfectHashOnlineJit.c"])

    def test_release_layout_and_lookup_only(self):
        self.assertEqual(self.run_online(release=True), RAW + UNSUPPORTED)
        self.run_online(lookup_only=True)

    def test_llvm_parity_failure_preserves_submission(self):
        self.run_online(parity_failure=True)

    def test_unsupported_llvm_rows_are_retained(self):
        self.assertEqual(self.run_online(), RAW + UNSUPPORTED)

    def test_failed_llvm_build_ignores_stale_library(self):
        self.assertEqual(self.run_online(build_status=1), RAW)
