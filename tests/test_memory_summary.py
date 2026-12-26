# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Keep optional hardware details tied to the winning run and out of legacy rows."""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_pages_site as pages  # noqa: E402
import rebuild_leaderboard as leaderboard  # noqa: E402


class MemorySummaryTests(unittest.TestCase):
    def test_partial_measurements(self):
        for hw, expected in (
            ({}, ""),
            (dict(memory_total_bytes=512 << 20), "512 MiB"),
            (dict(memory_total_bytes=128 << 30, memory_type="LPDDR5X"), "128 GiB LPDDR5X"),
            (dict(memory_type="DDR5", memory_configured_speed_mts=4800,
                  memory_rated_speed_mts=4800), "DDR5-4800"),
            (dict(memory_type="DDR4", memory_rated_speed_mts=3200), "DDR4 rated 3200 MT/s"),
            (dict(memory_configured_speed_mts=5600), "5600 MT/s"),
            (dict(memory_type="unrecognized"), ""),
        ):
            with self.subTest(hw=hw):
                self.assertEqual(leaderboard.memory_summary(hw), expected)

    def test_generated_run_details(self):
        hw = dict(memory_total_bytes=64 << 30, memory_type="DDR5", memory_populated_dimms=2,
                  memory_configured_speed_mts=4800, memory_rated_speed_mts=6000,
                  asymmetric_l3=True, l3_cache_bytes=96 << 20, l3_min_slice_bytes=32 << 20,
                  l3_max_slice_bytes=96 << 20, l3_total_bytes=128 << 20)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "README.md").write_text(f"{leaderboard.BEGIN_MARKER}\n{leaderboard.END_MARKER}")
            for name, speed, hardware in (("a", 2, {}), ("b", 1, hw)):
                run = root / "data" / "sample" / "example" / name
                run.mkdir(parents=True)
                sub = dict(platform_slug="sample", github_user="", perfecthash_commit="a" * 40,
                           os="Windows", affinity="0:10")
                (run / "submission.json").write_text(json.dumps(sub))
                (run / "hardware.json").write_text(json.dumps(hardware))
                (run / "results.csv").write_text("fixture,hash,tier,ns_per_key\n"
                                                 f"Uniform32_31016,MultiplyShiftRX,AOT_C_Shared,{speed}\n")
            with patch.object(leaderboard, "ROOT", root), patch.object(sys, "argv", ["rebuild"]):
                leaderboard.main()
            legacy, current = json.loads((root / "data/all_runs.json").read_bytes())
            self.assertEqual(json.loads((root / "data/leaderboard.json").read_bytes()), [current])
            with (root / "data/all_runs.csv").open(encoding="utf-8", newline="") as fp:
                first, second = csv.DictReader(fp)
            self.assertEqual(first["memory_summary"], "")
            self.assertEqual(second["memory_summary"], "64 GiB DDR5-4800 (rated 6000)")
            self.assertEqual(second["memory_summary"], current["memory_summary"])
            self.assertEqual(second["l3_summary"], current["l3_summary"])
            self.assertNotIn("memory_summary", legacy)
            self.assertNotIn("RAM ·", pages.row(1, legacy))
            row = pages.row(1, current)
            self.assertIn("RAM · 64 GiB DDR5-4800 (rated 6000) · 2 modules", row)
            self.assertIn("L3 · 96 MiB on CPU 0:10 · 32–96 MiB per slice (128 MiB total)", row)
            self.assertNotIn("on CPU", leaderboard.l3_summary(hw, "default"))
            self.assertIn("on CPU 6", leaderboard.l3_summary(hw, "6"))
            current.update(memory_summary="<text>", l3_summary="<text>")
            self.assertEqual(pages.row(1, current).count("&lt;text&gt;"), 2)
