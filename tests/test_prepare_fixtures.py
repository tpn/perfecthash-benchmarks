# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Exercise CompactPilot cache hits and misses without running the native solver."""
import io
import os
from pathlib import Path
import subprocess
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
            driver = root / "driver"
            driver.write_bytes(b"binary")
            (root / "benchmark-targets.txt").write_text(f"online\n{driver}\nlib\n\n", encoding="utf-8")
            source = root / "extra/extra.c"
            source.parent.mkdir()
            source.write_bytes(b"source")
            for name in ("c00", "c24", "c36"):
                (out / f"{name}.keys").write_bytes(b"input")

            def prepare(cmd, **kwargs):
                self.assertEqual(cmd, [str(driver), "prepare", str(out)])
                for name in ("c00", "c24", "c36", "p1m", "p10m"):
                    (out / f"{name}.pilot").write_bytes(b"pilot")
                for name in ("p1m", "p10m"):
                    (out / f"{name}.keys").write_bytes(b"keys")

            argv = ["prepare_fixtures.py", str(root), str(root), str(out)]
            with (patch.object(fixtures, "__file__", str(root / argv[0])),
                  patch.object(sys, "argv", argv), patch.object(sys, "stderr", io.StringIO()),
                  patch.dict(os.environ, PH_BENCH_PERFECTHASH_COMMIT="a" * 40),
                  patch.object(fixtures.subprocess, "run", side_effect=prepare) as run):
                def check_rebuild():
                    run.reset_mock()
                    fixtures.main()
                    fixtures.main()
                    run.assert_called_once()

                check_rebuild()
                for path in [*out.glob("*.pilot"), out / "p1m.keys", out / "p10m.keys"]:
                    with self.subTest(missing=path.name):
                        path.unlink()
                        check_rebuild()

                (out / "p1m.pilot").write_bytes(b"other")
                check_rebuild()
                (out / "c00.keys").write_bytes(b"other")
                check_rebuild()
                source.write_bytes(b"changed")
                check_rebuild()
                os.environ["PH_BENCH_PERFECTHASH_COMMIT"] = "b" * 40
                run.side_effect = subprocess.CalledProcessError(1, "extra")
                with self.assertRaises(subprocess.CalledProcessError):
                    fixtures.main()
                run.side_effect = prepare
                check_rebuild()
                del os.environ["PH_BENCH_PERFECTHASH_COMMIT"]
                check_rebuild()
                driver.write_bytes(b"updated")
                check_rebuild()
