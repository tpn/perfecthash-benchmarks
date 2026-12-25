# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Attribute the fastest lookup to the toolchain that built it."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import rebuild_leaderboard as leaderboard  # noqa: E402


class CompilerAttributionTests(unittest.TestCase):
    def winner(self, tier, cmake):
        with tempfile.TemporaryDirectory() as root, patch.object(leaderboard, "ROOT", Path(root)):
            run = Path(root) / "run"
            run.mkdir()
            sub = dict(platform_slug="sample", github_user="tester", perfecthash_commit="a" * 40)
            aot = dict(c_compiler="clang version 21.1", cxx_compiler="clang version 20.0",
                       rust_compiler="rustc 1.90.0")
            (run / "submission.json").write_text(json.dumps(sub))
            (run / "hardware.json").write_text("{}")
            (run / "toolchain.json").write_text(json.dumps(dict(
                compilers_and_tools=aot, cmake_configuration=cmake)))
            (run / "results.csv").write_text(
                "fixture,hash,tier,ns_per_key\n"
                f"Uniform32_31016,MultiplyShiftRX,{tier},1.0\n")
            return leaderboard.summarize_run(run)["winning_compiler"]

    def test_distinct_compilers(self):
        cmake = dict(c_compiler="MSVC 19.44", cxx_compiler="Clang 18.1")
        for tier, expected in (
            ("C_Portable_Scalar", "MSVC 19.44"),
            ("C_Portable_BatchPrefetch", "MSVC 19.44"),
            ("AOT_C_Shared", "Clang 21.1"),
            ("AOT_CPP_Native_Batch", "Clang 20.0"),
            ("AOT_Rust_Inline", "rustc 1.90.0"),
            ("RawDog_SIMD", "RawDog JIT"),
            ("LLVM_MCJIT_Batch", "LLVM MCJIT"),
        ):
            with self.subTest(tier=tier):
                self.assertEqual(self.winner(tier, cmake), expected)

    def test_unavailable_c_compiler(self):
        for cmake in ({}, None, {"c_compiler": None}, {"c_compiler": 123}):
            with self.subTest(cmake=cmake):
                self.assertEqual(self.winner("C_Portable_Scalar", cmake), "—")
