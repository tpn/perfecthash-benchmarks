# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Tests for the frozen study protocol and paired calculations."""

import unittest
from statistics import median

import analyze


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lines = (analyze.HERE / "samples.csv").read_text(encoding="ascii").splitlines()
        cls.fixtures = analyze.read_manifest()
        cls.cells = analyze.read_samples(cls.lines, cls.fixtures)

    def test_sample_counts(self):
        self.assertEqual(len(self.cells), 4 * (48 + 6 + 6))
        self.assertEqual(len(self.lines) - 1, 4320)
        for (processor, _, _, _), pairs in self.cells.items():
            mhz = 2808 if processor == "A725" else 3900
            for pair in pairs:
                for sample in pair:
                    self.assertEqual((sample.before, sample.after), (mhz, mhz))

    def test_order_and_same_code_controls(self):
        for mode in ("AB", "AA", "BB"):
            pairs = self.cells["X925", 15, mode, "c24"]
            # Recover the named sides from their explicit indices in the file.
            sides = [[], []]
            for line in self.lines[1:]:
                row = line.split(",")
                if row[:4] == ["X925", "15", mode, "c24"]:
                    sides[int(row[6])].append(int(row[8]) / int(row[7]))
            self.assertEqual([[s.ns for s in p] for p in pairs], list(map(list, zip(*sides))))
            self.assertEqual(analyze.speedup(pairs), median(sides[0]) / median(sides[1]))

    def test_invalid_fields(self):
        for name, value in (
            ("processor", "unknown"), ("case", "c48"), ("cpu", "1"),
            ("mode", "BA"), ("placement", "-1"),
            ("step", "1"), ("side", "1"), ("keys", "500000"),
            ("elapsed_ns", "0"), ("elapsed_ns", "2.0"), ("rawdog", "1"),
            ("cpu_before", "1"), ("cpu_after", "1"), ("mhz_before", "0"),
            ("mhz_after", "unknown"), ("mhz_before", "123456"),
        ):
            with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                row = self.lines[1].split(",")
                row[analyze.HEADER.index(name)] = value
                analyze.read_samples([self.lines[0], ",".join(row), *self.lines[2:]], self.fixtures)

    def test_shape(self):
        for lines in (
            [self.lines[0] + ",extra", *self.lines[1:]],
            [self.lines[0], self.lines[1] + ",extra", *self.lines[2:]],
            [self.lines[0], self.lines[1], *self.lines[1:]],
            self.lines[:-1],
            self.lines + [self.lines[-1]],
        ):
            with self.assertRaises(ValueError):
                analyze.read_samples(lines, self.fixtures)


if __name__ == "__main__":
    unittest.main()
