# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Check balanced order, the time denominator and equal case weights."""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "cpu_controls", Path(__file__).with_name("analyze.py"))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def series(name, before, after):
    for i in range(6):
        for j, arm in enumerate("BAAB" if i % 2 else "ABBA"):
            ns = before if arm == "A" else after
            yield dict(case=name, block=i, slot=j, arm=arm, queries=8,
                       times_ns=" ".join([str(ns)] * 8 + [str(ns * 100)]))


class ControlTests(unittest.TestCase):
    def test_uses_reference_for_both_directions(self):
        stats, _ = study.compute(series("foo", 100, 110), 1)
        for field in ("ab", "ba", "delta"):
            self.assertAlmostEqual(stats[field], 10)
        self.assertEqual(stats["over"], 6)
        self.assertEqual(stats["aa"], 0)
        self.assertEqual(stats["bb"], 0)
        self.assertEqual(stats["noise"], 0)
        self.assertEqual(stats["samples_per_arm"], 108)
        self.assertEqual(stats["slow"], {"A": 12, "B": 12})
        self.assertAlmostEqual(stats["means"]["A"], 150)
        self.assertAlmostEqual(stats["means"]["B"], 165)

    def test_time_order_for_repeats(self):
        values = study.contrast([("ABBA", [100, 200, 100, 125]),
                                 ("BAAB", [200, 100, 125, 100])])
        self.assertAlmostEqual(values["aa"], 25)
        self.assertAlmostEqual(values["bb"], -50)
        self.assertAlmostEqual(values["ab"], 40)
        self.assertAlmostEqual(values["ba"], 40)

    def test_fixtures_weighted_equally(self):
        rows = [*series("large", 10000, 12000), *series("small", 10, 9),
                *series("middle", 50, 51)]
        stats, _ = study.compute(reversed(rows), 3)
        self.assertAlmostEqual(stats["delta"], 2)
        self.assertEqual(stats["cases"], 1)

    def test_corrupt_inputs(self):
        for change in (dict(times_ns="0"), dict(queries=10), dict(slot=1),
                       dict(arm="B"), dict(block=-1)):
            rows = list(series("foo", 100, 101))
            rows[0].update(change)
            with self.assertRaises(ValueError):
                study.compute(rows, 1)
        with self.assertRaises(ValueError):
            study.compute(list(series("foo", 100, 101))[1:], 1)

    def test_rejects_unbalanced_order(self):
        rows = list(series("demo", 100, 150))
        for slot in range(4):
            rows[slot].update(arm=rows[slot + 4]["arm"])
        with self.assertRaisesRegex(ValueError, "unbalanced"):
            study.compute(rows, 1)

    def test_mean_and_median_with_slow_samples(self):
        rows = list(series("demo", 100, 100))
        for row in rows:
            if row["arm"] == "B":
                row["times_ns"] = " ".join(["100"] * 8 + ["200"])
        stats, _ = study.compute(rows, 1)
        self.assertEqual(stats["delta"], 0)
        self.assertEqual(stats["slow"], {"A": 12, "B": 0})
        self.assertLess(stats["means"]["B"], stats["means"]["A"])

    def test_replay(self):
        self.assertEqual(study.render(study.HERE),
                         (study.HERE / "summary.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
