# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Exercise CompactPilot cache hits and misses without running the native solver."""
import io
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness"))
import prepare_fixtures as fixtures  # noqa: E402


class PilotCacheTests(unittest.TestCase):
    def test_prepare_only_on_cache_miss(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            out = root / "fixtures"
            out.mkdir()
            # Isolate the pilot stage from the independent CHM replay.
            (root / "manifest").mkdir()
            (root / "manifest/manifest.json").write_text("[]")
            (root / "manifest/cases.txt").write_text("")
            (root / "benchmark-targets.txt").write_text("online\nextra\nlib\n\n")
            for name, count in (("c00", 31_016), ("c24", 31_016), ("c36", 100_000),
                                ("p1m", 1_000_000), ("p10m", 10_000_000)):
                with (out / f"{name}.keys").open("wb") as keys:
                    keys.truncate(4 * count)
                # One bucket and one remap entry, just enough to check size.
                table = struct.pack("<5Q", count, 1, 1, 1, count + 1) + bytes(5)
                (out / f"{name}.pilot").write_bytes(table)

            argv = ["prepare_fixtures.py", str(root), str(root), str(out)]
            with (patch.object(fixtures, "__file__", str(root / argv[0])),
                  patch.object(sys, "argv", argv), patch.object(sys, "stderr", io.StringIO()),
                  patch.object(fixtures.subprocess, "run") as run):
                fixtures.main()
                run.assert_not_called()
                for path in [*out.glob("*.pilot"), out / "p1m.keys", out / "p10m.keys"]:
                    with self.subTest(missing=path.name):
                        hidden = path.rename(path.with_suffix(".missing"))
                        fixtures.main()
                        run.assert_called_once()
                        self.assertEqual(run.call_args.args[0], ["extra", "prepare", str(out)])
                        run.reset_mock()
                        hidden.rename(path)

            pilot = out / "p10m.pilot"
            table = pilot.read_bytes()
            pilot.write_bytes(table[:-1])
            self.assertFalse(fixtures.pilot_fixtures_ready(out))
            pilot.write_bytes(table)
            os.utime(pilot, (1, 1))
            self.assertFalse(fixtures.pilot_fixtures_ready(out))
            pilot.write_bytes(table)
            keys = out / "p10m.keys"
            keys.write_bytes(b"")
            os.utime(keys, (1, 1))
            self.assertFalse(fixtures.pilot_fixtures_ready(out))
