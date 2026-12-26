# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Keep benchmark kernel labels tied to the timed implementation."""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_pages_site as pages  # noqa: E402
import rebuild_leaderboard as lb  # noqa: E402

OLD = "ca03b8ccd5edf35497c3cecf240fe3545202e1de"
CURRENT = "4b9f128ae7c4578dacff03708f8b33682287d42c"


class KernelAttributionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.run = root / "data/sample/user/demo"
        self.run.mkdir(parents=True)
        use_root = patch.object(lb, "ROOT", root)
        use_root.start()
        self.addCleanup(use_root.stop)
        (root / "README.md").write_text(lb.BEGIN_MARKER + "\n" + lb.END_MARKER)
        sub = dict(platform_slug="sample", github_user="user", perfecthash_commit=CURRENT)
        (self.run / "submission.json").write_text(json.dumps(sub))
        (self.run / "hardware.json").write_text("{}")
        self.cmake = dict(c_compiler="GNU 13", cxx_compiler="Clang 18")
        tools = dict(cxx_compiler="clang version 21.1")
        tc = dict(compilers_and_tools=tools, cmake_configuration=self.cmake)
        (self.run / "toolchain.json").write_text(json.dumps(tc))

    def summary(self, extra):
        (self.run / "results.csv").write_text(
            "fixture,hash,tier,isa,ns_per_key\n"
            "Uniform32_31016,MultiplyShiftRX,AOT_CPP_Native_Batch,native,1\n" + extra)
        return lb.summarize_run(self.run)

    def test_mixed_compilers_and_jit(self):
        run = self.summary(
            "Uniform32_31016,MultiplyShiftRX,HashKeys,AVX2,0.3\n"
            "Uniform32_31016,MultiplyShiftR,HashKeys,AVX-512,0.2\n"
            "Uniform32_31016,CompactPilot,CompactPilot_C_Prefetch,Scalar,4\n"
            "Uniform32_31016,CompactPilot,CompactPilot_RawDog,AVX2,2\n"
            "Uniform32_100000,CompactPilot,CompactPilot_C_Prefetch,Scalar,1\n")
        self.assertEqual(run["winning_compiler"], "Clang 21.1")
        self.assertEqual(run["hk_best_language"], "C++")
        self.assertEqual(run["pilot_31k_tier"], "CompactPilot_RawDog")
        self.assertIsNone(run["pilot_31k_language"])
        for table in (lb.render_markdown([run], [run]), pages.row(1, run)):
            self.assertIn("AVX-512 · Clang 18", table)
            self.assertIn("RawDog JIT · AVX2", table)

    def test_prefetch_and_missing_hashkeys(self):
        run = self.summary("Uniform32_31016,CompactPilot,CompactPilot_C_Prefetch,Scalar,2\n")
        self.assertIsNone(run["hk_best_compiler"])
        self.assertEqual(lb.kernel_cell(run, "hk_best"), "—")
        self.assertEqual(run["pilot_31k_language"], "C++")
        self.assertEqual(lb.kernel_label(run, "pilot_31k"), "Prefetch · Scalar · Clang 18")

    def test_scalar_on_new_revision(self):
        submission = self.run / "submission.json"
        sub = json.loads(submission.read_text())
        sub["perfecthash_commit"] = "a" * 40
        submission.write_text(json.dumps(sub))
        self.cmake["sample_target_compile_commands"] = {"GraphImpl3.cpp": "clang++ -O3"}
        (self.run / "toolchain.json").write_text(json.dumps({"cmake_configuration": self.cmake}))
        run = self.summary("Uniform32_31016,MultiplyShiftRX,HashKeys,Scalar,0.2\n")
        self.assertEqual(run["hk_best_language"], "C++")
        self.assertEqual(run["hk_best_compiler"], "Clang 18")

    def test_archived_drivers(self):
        commands = {"GraphNeon.cpp": "/usr/bin/c++ -O3", "extra.c": "cl.exe /O2",
                    "GraphAvx.cpp": "cl.exe /TP", "PilotMphf.c": "/usr/bin/cc -O3"}
        tc = dict(cmake_configuration=dict(sample_target_compile_commands=commands),
                  compilers_and_tools=dict(cmake_c_compiler="Optimizing Compiler Version 19.52 for x64"))
        self.assertEqual(lb.native_kernel(tc, "a" * 40, "GraphNeon"), ("C++", "c++"))
        self.assertEqual(lb.native_kernel(tc, CURRENT, "GraphAvx"), ("C++", "MSVC 19.52"))
        self.assertEqual(lb.native_kernel(tc, OLD, "PilotMphf"), ("C", "cc"))
        self.assertEqual(lb.native_kernel({}, OLD, "GraphAvx"), ("C", None))
        self.assertEqual(lb.native_kernel({}, "b" * 40, "GraphAvx"), (None, None))
        tc["cmake_configuration"] = dict(configure_cmd=["-DCMAKE_C_COMPILER=cl"])
        self.assertEqual(lb.native_kernel(tc, OLD, "GraphNeon"), ("C", "MSVC"))
        self.assertEqual(lb.native_kernel(tc, CURRENT, "GraphNeon"), ("C++", None))

    def test_exports_and_sync_check(self):
        run = self.summary("Uniform32_31016,MultiplyShiftRX,HashKeys,NEON,0.2\n")
        self.assertIn("NEON · Clang 18 build", pages.row(1, run))
        with patch.object(sys, "argv", ["rebuild_leaderboard.py"]):
            lb.main()
            sys.argv.append("--check")
            lb.main()
            for table in ("leaderboard", "all_runs"):
                csv_path = lb.ROOT / f"data/{table}.csv"
                with csv_path.open(encoding="utf-8", newline="") as fp:
                    row, = csv.DictReader(fp)
                entry, = json.loads(csv_path.with_suffix(".json").read_text(encoding="utf-8"))
                self.assertEqual(row["hk_best_compiler"], "Clang 18")
                for field in ("hk_best_compiler", "hk_best_language", "hk_best_isa", "pilot_31k_tier",
                              "pilot_31k_compiler", "pilot_31k_language", "pilot_31k_isa"):
                    self.assertEqual(row[field], entry[field] or "")
                original = csv_path.read_bytes()
                csv_path.write_bytes(original.replace(b"Clang 18", b"stale"))
                with self.assertRaisesRegex(SystemExit, csv_path.name):
                    lb.main()
                csv_path.write_bytes(original)


    def test_empty_exports_replace_stale_results(self):
        self.summary("")
        with patch.object(sys, "argv", ["rebuild_leaderboard.py"]):
            lb.main()
            (self.run / "submission.json").unlink()
            lb.main()
            sys.argv.append("--check")
            lb.main()
            for table in ("leaderboard", "all_runs"):
                path = lb.ROOT / f"data/{table}.csv"
                self.assertEqual(len(path.read_bytes().splitlines()), 1)
                self.assertEqual(json.loads(path.with_suffix(".json").read_bytes()), [])
