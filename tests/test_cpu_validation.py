# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Check CPU policy and timing provenance with synthetic submissions."""
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import validate_submission as validator  # noqa: E402
from run_benchmark import RESULT_COLS, assemble_results, choose_run_dir, publish_run, sanitize_path_str, stage_run  # noqa: E402


class CpuValidationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.run = root / "data" / "sample" / "tester" / "demo"
        self.raw = self.run / "raw"
        self.raw.mkdir(parents=True)
        manifest = validator.MANIFEST.read_bytes()
        self.digest = hashlib.sha256(manifest).hexdigest()
        self.cases = json.loads(manifest)
        root_patch = patch.object(validator, "ROOT", root)
        root_patch.start()
        self.addCleanup(root_patch.stop)

    def test_fixed_manifest_matches_replay_and_preserves_archive(self):
        folder = validator.MANIFEST.parent
        raw = (folder / "historical-identities.json").read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "4fbc3f7ba0f4f38bbce1b4f6dfeb5aa11cc2e65b3a094fc077acdd35a949be7b")
        historical = json.loads(raw)
        self.assertEqual(len(historical), 48)
        self.assertEqual(len(self.cases), 40)
        self.assertEqual(len({case["id"] for case in self.cases}), 40)
        expected = []
        for case in self.cases:
            fields = [case[k] for k in ("id", "n", "h", "bits", "flags", "elements", "seed_count")]
            expected.append(" ".join(map(str, fields + case["seeds"])))
        self.assertEqual((folder / "cases.txt").read_text().splitlines(), expected)
        active = [c for c in self.cases if c["graph"] == "BipartiteFastRange" and c["fixture"] == "HologramWorld-31016"]
        self.assertEqual(len(active), 4)
        self.assertEqual({c["elements"] for c in active}, {65152})
        self.assertEqual({c["hash"] for c in active}, {"XorShiftMultiplyRX", "MultiplyXorShiftMultiplyRX"})
        self.assertEqual(sum(c["elements"] == 159296 for c in historical), 12)

    def prepare(self, os_name="Windows", legacy=False):
        (self.raw / "extra.jsonl").unlink(missing_ok=True)
        windows = os_name == "Windows"
        affinity = "default" if os_name == "macOS" else ("default" if legacy else "1:2") if windows else "2"
        self.sub = dict(platform_slug="sample", github_user="tester", perfecthash_commit="a" * 40,
                        manifest_sha256=self.digest, cpu_display="Synthetic", os=os_name, affinity=affinity)
        self.hw = dict(platform_slug="sample", cpu_model="Synthetic", os=os_name)
        self.inv = dict(affinity=affinity)
        self.toolchain = dict(perfecthash_source={"git_commit": "a" * 40}, compilers_and_tools={"cc": "cc"},
                              cmake_configuration={"config": "Release"}, benchmark_invocations=self.inv,
                              aot_compilations={})
        self.sub["schema_version"] = self.toolchain["schema_version"] = 1
        records = []
        for i, case in enumerate(self.cases[:24]):
            record = dict(status="ok", id=case["id"], tier="AOT_C_Shared", width=1, isa="native", is_vector=False,
                          queries=8 * case["n"], samples_ns=[1000 + i + j for j in range(9)])
            if not legacy:
                if windows:
                    record.update(windows_samples=[[1, 2, 3200, 3200] * 2] * 9, windows_qos="high")
                else:
                    record.update(linux_samples=[[2, 3000000] * 2] * 9)
            records.append(json.dumps(record))
        (self.raw / "aot.jsonl").write_text("\n".join(records) + "\n")
        self.rebuild(legacy)

    def rebuild(self, legacy=False):
        os_name, affinity = self.sub["os"], self.sub["affinity"]
        if not legacy and os_name == "Windows":
            self.inv["runner_argv"] = ["run.py", "--pin-cpu=1:2", "--windows-min-mhz", "2500"]
            self.inv["windows_cpu"] = validator.windows_summary(self.raw, affinity, "high", 2500)
        elif not legacy:
            self.inv["runner_argv"] = ["run.py", "--pin-cpu", "2"]
            self.inv["linux_cpu"] = validator.linux_summary(self.raw, affinity)
        self.rows = assemble_results(self.raw, self.cases, self.sub["cpu_display"], os_name, affinity)
        self.sub["measured_rows"] = len(self.rows)

    def errors(self):
        for name, data in (("submission", self.sub), ("hardware", self.hw), ("toolchain", self.toolchain)):
            (self.run / f"{name}.json").write_text(json.dumps(data))
        with (self.run / "results.csv").open("w", encoding="utf-8", newline="") as fp:
            writer = csv.DictWriter(fp, fieldnames=RESULT_COLS)
            writer.writeheader()
            writer.writerows(self.rows)
        return "\n".join(validator.validate_run_dir(self.run, self.digest, data_root=self.run.parents[2]))

    def test_optional_hardware(self):
        self.prepare()
        self.assertEqual(self.errors(), "")
        self.hw.update(memory_type="DDR5", memory_total_bytes=64 << 30, memory_populated_dimms=2,
                       memory_configured_speed_mts=4800, memory_rated_speed_mts=6000,
                       cache_scope="Windows cache records for the pinned logical processor",
                       asymmetric_l3=True, l3_min_slice_bytes=32 << 20, l3_max_slice_bytes=96 << 20,
                       l3_total_bytes=128 << 20, l3_cache_bytes=96 << 20)
        self.assertEqual(self.errors(), "")
        for field, value in (
            ("memory_total_bytes", True), ("memory_total_bytes", -1), ("memory_total_bytes", 1 << 64),
            ("memory_populated_dimms", 0), ("memory_populated_dimms", 2.0),
            ("memory_configured_speed_mts", "4800"), ("memory_rated_speed_mts", 4000),
            ("memory_configured_speed_mts", 65535), ("memory_rated_speed_mts", None),
            ("memory_type", "DDR5 private"), ("memory_type", []), ("memory_type", "Unknown"),
            ("memory_part_number", "private"), ("SerialNumber", "private"), ("cache_scope", "private"),
            ("cache_scope", "Linux cache records for the pinned logical processor"),
            ("asymmetric_l3", 1), ("asymmetric_l3", False), ("l3_min_slice_bytes", 96 << 20),
            ("l3_total_bytes", 96 << 20), ("l3_max_slice_bytes", -1), ("l3_cache_bytes", 128 << 20),
        ):
            with self.subTest(field=field, value=value), patch.dict(self.hw, {field: value}):
                error = self.errors()
                self.assertIn("hardware.json", error)
                self.assertNotIn("private", error)
        unpinned = {k: v for k, v in self.hw.items() if k != "cache_scope"}
        with self.assertRaisesRegex(ValueError, "l3_cache_bytes"):
            validator.validate_hardware(unpinned, "default")
        unpinned["l3_cache_bytes"] = unpinned["l3_total_bytes"]
        validator.validate_hardware(unpinned, "default")
        self.hw.pop("l3_total_bytes")
        self.assertIn("asymmetric_l3", self.errors())

    def test_duplicate_hardware_field(self):
        self.prepare()
        self.assertEqual(self.errors(), "")
        (self.run / "hardware.json").write_text('{"memory_type":"private","memory_type":"DDR4"}')
        errors = validator.validate_run_dir(self.run, self.digest, data_root=self.run.parents[2])
        self.assertIn("duplicate hardware field", errors[0])
        (self.run / "hardware.json").write_text("[]")
        errors = validator.validate_run_dir(self.run, self.digest, data_root=self.run.parents[2])
        self.assertIn("must be JSON objects", errors[0])

    def test_frequency_rejection_preserves_previous_run(self):
        destination = self.run
        (destination / "submission.json").write_text("{}")
        old_raw = destination / "raw" / "aot.jsonl"
        old_raw.write_text("previous")
        with self.assertRaisesRegex(SystemExit, "overwrite-run"):
            choose_run_dir(destination.parent, "demo", "demo", False)
        self.assertEqual(choose_run_dir(destination.parent, "demo", "demo", True), destination)
        self.run = stage_run(destination)
        self.raw = self.run / "raw"
        self.prepare()
        self.inv["runner_argv"][-1] = "3500"
        self.assertIn("3500", self.errors())
        with self.assertRaisesRegex(SystemExit, "3500"):
            publish_run(self.run, destination, self.digest, replace=True)
        self.assertEqual(old_raw.read_text(), "previous")
        self.assertTrue((self.raw / "aot.jsonl").is_file())
        self.assertEqual(validator.discover_runs(validator.ROOT / "data"), [destination])

        self.inv["runner_argv"][-1] = "2500"
        self.assertEqual(self.errors(), "")
        with self.assertRaises(FileExistsError):
            publish_run(self.run, destination, self.digest, replace=False)
        rename = Path.rename

        def fail_replacement(source, target):
            if source == self.run:
                raise OSError("simulated rename failure")
            return rename(source, target)

        with patch.object(Path, "rename", fail_replacement), self.assertRaisesRegex(OSError, "rename failure"):
            publish_run(self.run, destination, self.digest, replace=True)
        self.assertEqual(old_raw.read_text(), "previous")
        self.assertTrue((self.raw / "aot.jsonl").is_file())
        self.assertEqual(validator.discover_runs(validator.ROOT / "data"), [destination])
        publish_run(self.run, destination, self.digest, replace=True)
        self.assertNotEqual(old_raw.read_text(), "previous")
        self.assertEqual(validator.discover_runs(validator.ROOT / "data"), [destination])
        self.assertFalse(validator.validate_run_dir(destination, self.digest))

    def test_raw_telemetry_requires_matching_summary(self):
        for system, key in (("Windows", "windows_cpu"), ("Linux", "linux_cpu"), ("WSL2", "linux_cpu")):
            with self.subTest(system=system):
                self.prepare(system)
                self.rows.reverse()
                self.assertEqual(self.errors(), "")
                del self.inv["runner_argv"]
                summary = self.inv.pop(key)
                self.assertIn(key, self.errors())
                self.inv["linux_cpu" if key == "windows_cpu" else "windows_cpu"] = summary
                self.assertIn("platform", self.errors())

    def test_legacy_and_explicit_windows_policy(self):
        self.prepare("Linux", legacy=True)
        self.inv["runner_argv"] = ["run.py", "--pin-cpu", "2"]
        self.assertEqual(self.errors(), "")
        self.prepare(legacy=True)
        self.assertEqual(self.errors(), "")
        self.inv["runner_argv"] = ["run.py", "--pin-cpu", "2"]
        self.assertEqual(self.errors(), "")
        for flags in (["--pin-cpu", "0:2"], ["--windows-qos=high"], ["--windows-min-mhz", "2500"]):
            with self.subTest(flags=flags):
                self.inv["runner_argv"] = ["run.py", *flags]
                self.assertIn("windows_cpu", self.errors())
        self.inv["runner_argv"] = ["run.py", "--pin-cpu", "2"]
        self.sub["affinity"] = self.inv["affinity"] = "0:2"
        self.assertIn("windows_cpu", self.errors())

    def test_requested_policy_cannot_be_overridden_by_summary(self):
        self.prepare()
        for flags in (["--pin-cpu=0:2"], ["--windows-qos", "default"], ["--windows-min-mhz=1000"],
                      ["--windows-min-mhz", "3500"], ["--windows-min-mhz"]):
            with self.subTest(flags=flags):
                self.inv["runner_argv"] = ["run.py", "--pin-cpu", "1:2", *flags]
                self.assertTrue(self.errors())
        self.prepare("Linux")
        self.inv["runner_argv"] = ["run.py"]
        self.assertEqual(self.errors(), "")
        self.inv["runner_argv"] = ["run.py", "--pin-cpu=3"]
        self.assertIn("--pin-cpu", self.errors())

    def test_windows_display_name(self):
        self.prepare()
        self.sub["cpu_display"] = "Synthetic™"
        self.rebuild()
        self.assertEqual(self.errors(), "")

    def test_profile_paths_with_spaces(self):
        builder = Path(__file__).resolve().parents[1] / "harness/aot/build.py"
        sanitize_arg = runpy.run_path(str(builder))["sanitize_arg"]
        path = self.run / "toolchain.json"
        for parent in ("D:" + "\\Users\\", "\\Users\\", "c:" + "/USERS/", "/Users/", "/" + "home/"):
            raw = parent + "Sample O'Name" + parent[-1] + "src"
            path.write_text(json.dumps([raw]), encoding="utf-8")
            errors = []
            validator.scan_text_for_pii(path, errors)
            self.assertTrue(errors)
            for scrub in (sanitize_path_str, sanitize_arg):
                self.assertEqual(scrub(raw, []), "<redacted-local-path>")
        first = "D:" + r"\Users\Example One"
        second = "C:" + r"\Users\Example Two\include"
        for command in (f"-I{first} -I{second}", first + ";" + second, "D:" + "/Users/Sample -Name/src",
                        "/" + "mnt/Team Drive/Sample O'Name/bin", "-I/" + r"home/Name\ Example/include",
                        "-I/" + "mnt/one -I/" + "mnt/two/Name/include"):
            self.assertEqual(sanitize_path_str(command, []), "<redacted-local-path>")
            path.write_text(json.dumps([command]))
            errors = []
            validator.scan_text_for_pii(path, errors)
            self.assertTrue(errors)
        self.assertEqual(sanitize_arg(first + "/src", [(first, "<project>")]), "<project>/src")
        path.write_text(json.dumps("D:" + r"\Users\<user>\src"))
        errors = []
        validator.scan_text_for_pii(path, errors)
        self.assertFalse(errors)
        for suffix in (".json", ".jsonl"):
            path = self.raw / ("paths" + suffix)
            path.write_text(r'{"arg":"\u002fhome\u002f\u00c9xample/src","arg":"safe"}')
            errors = []
            validator.scan_text_for_pii(path, errors)
            self.assertTrue(errors)
            self.assertNotIn("xample", errors[0])

    def test_profile_compiler_preserves_flags(self):
        home = "/" + "home/example"
        with patch.object(Path, "home", return_value=PurePosixPath(home)):
            cmd = home + "/llvm/bin/clang -O3 -mcpu=native -c file.c"
            self.assertEqual(sanitize_path_str(cmd, []), "<profile>/llvm/bin/clang -O3 -mcpu=native -c file.c")
            self.assertEqual(sanitize_path_str("clang 17.0 " + home + "/llvm", []), "clang 17.0 <profile>/llvm")
            self.assertEqual(sanitize_path_str(home + " extra/llvm", []), "<redacted-local-path>")
            self.assertEqual(sanitize_path_str(home + r"\ extra/llvm", []), "<redacted-local-path>")

    def test_custom_home_and_sibling_profiles(self):
        for home in (Path("/srv/accounts/example"), PureWindowsPath("D:" + r"\Users\example")):
            with patch.object(Path, "home", return_value=home):
                cc = home / "bin" / "clang"
                self.assertEqual(sanitize_path_str(str(cc), []).replace("\\", "/"), "<profile>/bin/clang")
                self.assertEqual(sanitize_path_str(cc.as_posix(), []), "<profile>/bin/clang")
                self.assertEqual(sanitize_path_str(str(home), []), "<redacted-local-path>")
                sibling = home / ".." / "another" / "bin"
                self.assertEqual(sanitize_path_str("-I" + str(sibling), []), "<redacted-local-path>")

    def test_escaped_custom_home(self):
        with patch.object(Path, "home", return_value=PurePosixPath("/srv/accounts/Example One")):
            cmd = r"cc -I/srv/accounts/Example\ One/include"
            self.assertEqual(sanitize_path_str(cmd, []), "<redacted-local-path>")

    def test_mixed_windows_paths_and_project_traversal(self):
        windows = PureWindowsPath(r"D:\Profiles\Example")
        with patch.object(Path, "home", return_value=windows):
            cmd = r"d:/profiles\EXAMPLE/bin/clang.exe -O3"
            self.assertEqual(sanitize_path_str(cmd, []), "<profile>/bin/clang.exe -O3")
            escaped = repr([str(windows / "bin" / "rustc.exe"), "-O"])
            self.assertNotIn("Example", sanitize_path_str(escaped, []))
            project = windows / "repo"
            arg = "-I" + str(project / ".." / ".." / "another" / "bin")
            self.assertEqual(sanitize_path_str(arg, [(str(project), "<repo>")]), "<redacted-local-path>")

    def test_same_row_count_different_identity_or_timing(self):
        self.prepare()
        for field in ("id", "fixture", "tier", "width", "isa", "queries", "samples", "ns_per_key",
                      "q1_ns_per_key", "q3_ns_per_key", "min_ns_per_key", "gkeys_per_s"):
            with self.subTest(field=field):
                original = self.rows[0][field]
                self.rows[0][field] = "8"
                self.assertIn("results.csv", self.errors())
                self.rows[0][field] = original

    def test_aligned_short_samples_and_inflated_queries(self):
        for change in ("samples", "queries"):
            with self.subTest(change=change):
                self.prepare("Linux")
                path = self.raw / "aot.jsonl"
                records = path.read_text().splitlines()
                row = json.loads(records[0])
                if change == "samples":
                    row["samples_ns"].pop()
                    row["linux_samples"].pop()
                else:
                    row["queries"] *= 2
                records[0] = json.dumps(row)
                path.write_text("\n".join(records) + "\n")
                self.rebuild()
                self.assertIn("9 positive timing samples" if change == "samples" else "queries per sample",
                              self.errors())

    def test_online_hashkeys_and_pilot_queries(self):
        self.prepare()
        base = json.loads((self.raw / "aot.jsonl").read_text().splitlines()[0])
        online = dict(base, id="c36", tier="RawDog_SIMD", isa="NEON", width=4, is_vector=True, jit_state=31, lanes=4, queries=800_000)
        del base["id"]
        hashed = dict(base, fixture="HologramWorld-31016", hash="MultiplyShiftR", graph="ClassicPow2",
                      bits=16, n=31_016, tier="HashKeys", isa="Scalar", width=1,
                      vertex_bits=16, is_vector=False, queries=527_272)
        pilot = dict(base, hash="CompactPilot", graph="CompactPilot", bits=8, isa="Scalar", width=1, is_vector=False, tier="CompactPilot_C_Prefetch")
        pilots = [dict(pilot, fixture=f"Uniform32_{n}", n=n, queries=q) for n, q in (
            (31_016, 527_272), (100_000, 500_000), (1_000_000, 1_000_000), (10_000_000, 10_000_000))]
        for row in (online, hashed, *pilots):
            with self.subTest(tier=row["tier"], queries=row["queries"]):
                path = self.raw / ("online.jsonl" if row is online else "extra.jsonl")
                path.write_text(json.dumps(row))
                self.rebuild()
                self.assertEqual(self.errors(), "")
                path.write_text(json.dumps(dict(row, queries=row["queries"] + 1)))
                self.rebuild()
                self.assertIn("queries per sample", self.errors())
                path.unlink()
        path.write_text(json.dumps(dict(hashed, n=100_000)))
        self.rebuild()
        self.assertIn("fixture size", self.errors())
        path.write_text(json.dumps(dict(pilots[0], id="c00", queries=248_128)))
        self.rebuild()
        self.assertIn("fixture IDs", self.errors())
        path.write_text(json.dumps(dict(pilots[-1], n=20_000_000, queries=20_000_000)))
        self.rebuild()
        self.assertIn("fixture size", self.errors())

    def prepare_lookup(self, os_name):
        legacy = os_name == "macOS"
        self.prepare(os_name, legacy)
        base = json.loads((self.raw / "aot.jsonl").read_text().splitlines()[0])
        tiers = validator.DRIVER_TIERS["aot.jsonl"] - {"AOT_Rust_Inline"}
        self.toolchain["compilers_and_tools"].update(c_compiler="cc", cxx_compiler="c++")
        self.sub["cxx_compiler"] = "c++"
        units = self.toolchain["aot_compilations"] = {}
        for unit in set(validator.AOT_UNITS.values()) - {"Rust"}:
            compiler = "cc" if unit == "C" else "c++"
            source = "lookup.c" if unit == "C" else "driver.cpp"
            flags = {"Portable": ["-DAOT_PORTABLE"], "ScalarStore": ["-DAOT_SCALAR_STORE"]}.get(unit, [])
            units[unit] = dict(compile_unit_us=20, compiler=compiler, file=unit,
                               cmd=[compiler, *flags, f"<harness_aot>/{source}", "-o", f"<aot_build>/{unit}"])
        records = [dict(base, id=f["id"], tier=t, queries=8 * f["n"],
                        isa="portable" if "Portable" in t else "native",
                        is_vector=False if t in ("AOT_C_Shared", "AOT_CPP_Native_ScalarStore") else None,
                        compile_unit=validator.AOT_UNITS[t], compile_unit_us=20)
                   for f in self.cases for t in tiers]
        (self.raw / "aot.jsonl").write_text("\n".join(map(json.dumps, records)))
        del base["id"]
        sizes = {f["fixture"]: f["n"] for f in self.cases}
        sizes.update(Uniform32_1000000=1_000_000, Uniform32_10000000=10_000_000)
        pilots = [dict(base, fixture=k, n=n, hash="CompactPilot", graph="CompactPilot", bits=8,
                       isa="Scalar", width=1, is_vector=False, tier="CompactPilot_C_Prefetch", queries=((500_000 + n - 1) // n) * n)
                  for k, n in sizes.items()]
        (self.raw / "extra.jsonl").write_text("\n".join(map(json.dumps, pilots)))
        self.rebuild(legacy)
        self.inv.setdefault("runner_argv", ["run.py"]).append("--lookup-only")
        prefix = ["taskset", "-c", "2"] if os_name in ("Linux", "WSL2") else []
        self.inv["cpu_pinning_prefix"] = prefix
        self.inv["aot_stage_cmd"] = prefix + ["python", "-B", "<harness>/aot/run.py", "<fixtures>", "<aot_build>"]
        self.inv["extra_stage_cmd"] = prefix + ["extra", "lookup", "<fixtures>"]
        self.sub["arch"] = self.hw["arch"] = "x86_64"
        self.sub["schema_version"] = self.toolchain["schema_version"] = 2
        self.sub["llvm_mcjit_enabled"] = self.toolchain["compilers_and_tools"]["llvm_mcjit_enabled"] = False
        build = dict(manifest_sha256=self.digest, units=self.toolchain["aot_compilations"],
                     cpu="native", arch="x86_64", cases=[f["id"] for f in self.cases])
        (self.raw / "aot-build.json").write_text(json.dumps(build))

    def test_original_manifest_requires_original_commit(self):
        self.cases = json.loads(validator.MANIFEST.with_name("historical-identities.json").read_bytes())
        self.prepare("Linux", legacy=True)
        self.sub["manifest_sha256"] = next(iter(validator.LEGACY_MANIFEST_SHAS))
        self.assertIn("manifest_sha256 mismatch", self.errors())
        self.sub["perfecthash_commit"] = validator.LEGACY_COMMIT
        self.toolchain["perfecthash_source"]["git_commit"] = validator.LEGACY_COMMIT
        self.assertEqual(self.errors(), "")

    def test_abi3_rejects_mixed_geometry(self):
        self.prepare_lookup("Linux")
        self.assertEqual(self.errors(), "")
        self.sub["manifest_sha256"] = validator.PRE_ABI3_SHA
        self.assertIn("manifest_sha256 mismatch", self.errors())
        self.sub["perfecthash_commit"] = validator.PRE_ABI3_COMMIT
        self.toolchain["perfecthash_source"]["git_commit"] = validator.PRE_ABI3_COMMIT
        self.assertIn("case identity", self.errors())

    def test_previous_manifest_uses_previous_geometry(self):
        self.cases = json.loads(validator.MANIFEST.with_name("historical-identities.json").read_bytes())
        self.prepare_lookup("Linux")
        self.sub["perfecthash_commit"] = validator.PRE_ABI3_COMMIT
        self.toolchain["perfecthash_source"]["git_commit"] = validator.PRE_ABI3_COMMIT
        self.sub["manifest_sha256"] = validator.PRE_ABI3_SHA
        path = self.raw / "aot-build.json"
        build = json.loads(path.read_bytes())
        build["manifest_sha256"] = validator.PRE_ABI3_SHA
        path.write_text(json.dumps(build))
        self.assertEqual(self.errors(), "")
        self.sub["manifest_sha256"] = self.digest
        self.assertIn("case identity", self.errors())

    def test_current_schema_requires_raw_evidence(self):
        self.prepare_lookup("Linux")
        self.assertEqual(self.errors(), "")
        self.hw["cpu_model"] = "Different"
        self.assertIn("CPU model", self.errors())
        self.hw["cpu_model"] = self.sub["cpu_display"]
        self.toolchain["compilers_and_tools"]["cxx_compiler"] = "Different"
        self.assertIn("compiler identity", self.errors())
        self.toolchain["compilers_and_tools"]["cxx_compiler"] = "c++"
        self.sub["cxx_compiler"] = "other"
        self.assertIn("compiler identity", self.errors())
        self.sub["cxx_compiler"] = "c++"
        self.sub["manifest_sha256"] = next(iter(validator.LEGACY_MANIFEST_SHAS))
        self.assertIn("manifest_sha256 mismatch", self.errors())
        self.sub["manifest_sha256"] = self.digest
        del self.inv["linux_cpu"]
        (self.raw / "aot.jsonl").unlink()
        self.assertIn("measurements", self.errors())
        self.toolchain["schema_version"] = 1
        self.assertIn("schema versions", self.errors())
        del self.toolchain["schema_version"], self.sub["schema_version"]
        self.assertIn("schema versions", self.errors())

    def test_numeric_measurement_fields(self):
        self.prepare("Linux", legacy=True)
        for field in ("ns_per_key", "gkeys_per_s"):
            value = self.rows[0][field]
            for bad in ("inf", "nan"):
                self.rows[0][field] = bad
                self.assertIn("non-positive timing", self.errors())
            self.rows[0][field] = value
        for field in ("compile_warm_us", "q1_ns_per_key"):
            value = self.rows[0][field]
            self.rows[0][field] = "nan"
            self.assertIn("non-finite time", self.errors())
            self.rows[0][field] = value
        self.prepare_lookup("Linux")
        path = self.raw / "aot.jsonl"
        row = json.loads(path.read_text().splitlines()[0])
        path.write_text(json.dumps(dict(row, width=True)))
        self.assertIn("invalid measurement width", self.errors())

    def test_linux_stage_affinity(self):
        for system in ("Linux", "WSL2"):
            self.prepare_lookup(system)
            self.assertEqual(self.errors(), "")
            for key in ("cpu_pinning_prefix", "aot_stage_cmd", "extra_stage_cmd"):
                self.inv[key][2] = "5"
                self.assertTrue(self.errors())
                self.inv[key][2] = "2"
            self.inv["aot_stage_cmd"][-2:] = ["<aot_build>", "<fixtures>"]
            self.assertIn("driver commands", self.errors())
            self.inv["aot_stage_cmd"][-2:] = ["<fixtures>", "<aot_build>"]
        self.sub["measured_rows"] -= 1
        self.assertIn("measured_rows", self.errors())

    def test_current_macos_checks_queries_without_cpu_telemetry(self):
        self.prepare_lookup("macOS")
        self.assertEqual(self.errors(), "")
        path = self.raw / "aot.jsonl"
        lines = path.read_text().splitlines()
        row = json.loads(lines[0])
        row["queries"] *= 2
        lines[0] = json.dumps(row)
        path.write_text("\n".join(lines) + "\n")
        self.rebuild(legacy=True)
        self.assertIn("queries per sample", self.errors())

    def test_driver_coverage_and_dispatch(self):
        self.prepare_lookup("Linux")
        self.inv["runner_argv"].remove("--lookup-only")
        self.assertIn("driver commands", self.errors())
        self.inv["online_rawdog_stage_cmd"] = ["taskset", "-c", "2", "online", "<fixtures>", "0", str(len(self.cases) - 1), "raw"]
        self.inv["extra_stage_cmd"][-2] = "bench"
        self.assertIn("C_Portable", self.errors())
        online = json.loads((self.raw / "aot.jsonl").read_text().splitlines()[0])
        del online["compile_unit"], online["compile_unit_us"]
        online.update(tier="RawDog_SIMD", width=1, is_vector=False, jit_state=0)
        (self.raw / "online.jsonl").write_text(json.dumps(online))
        self.assertIn("compilation fields", self.errors())

    def test_unknown_platform_version_and_driver_identity(self):
        self.prepare_lookup("macOS")
        self.sub["os"] = self.hw["os"] = "linux"
        self.assertIn("platform", self.errors())
        self.prepare("Linux")
        self.toolchain["schema_version"] = True
        self.assertIn("schema versions", self.errors())
        self.toolchain["schema_version"] = 1
        path = self.raw / "aot.jsonl"
        records = path.read_text().splitlines()
        row = json.loads(records[0])
        for change, error in (({"tier": "AOT_unknown"}, "tier"), ({"elements": 3}, "fixture")):
            records[0] = json.dumps(dict(row, **change))
            path.write_text("\n".join(records))
            self.rebuild()
            self.assertIn(error, self.errors())

    def test_optional_driver_coverage(self):
        self.prepare_lookup("macOS")
        self.inv["runner_argv"].append("--pin-cpu=2")
        self.assertIn("macOS affinity", self.errors())
        self.inv["runner_argv"].pop()
        self.toolchain["aot_compilations"]["Rust"] = dict(
            compiler="rustc", verbose="rustc", file="output",
            cmd=["rustc", "<tmp>/inline.rs", "-o", "<aot_build>/output"])
        self.toolchain["compilers_and_tools"]["rust_compiler"] = "rustc"
        self.assertIn("AOT build", self.errors())
        build = json.loads((self.raw / "aot-build.json").read_bytes())
        build["units"] = self.toolchain["aot_compilations"]
        (self.raw / "aot-build.json").write_text(json.dumps(build))
        self.assertIn("compiler identity", self.errors())
        self.sub["rust_compiler"] = "rustc"
        self.assertIn("verbose Rust", self.errors())
        self.toolchain["compilers_and_tools"]["rust_verbose"] = "rustc"
        self.assertIn("AOT_Rust", self.errors())
        self.inv["runner_argv"].append("--no-rust")
        self.assertIn("optional", self.errors())
        self.prepare_lookup("Linux")
        extra = self.raw / "extra.jsonl"
        with extra.open("a") as output:
            output.write('\n{"status":"error","tier":"CompactPilot_C_Prefetch"}')
        self.assertIn("status", self.errors())

    def test_aot_build_time_matches_unit(self):
        self.prepare_lookup("Linux")
        build_file = self.raw / "aot-build.json"
        build = json.loads(build_file.read_bytes())
        unit_c = self.toolchain["aot_compilations"]["C"]
        command = unit_c.pop("cmd")
        build_file.write_text(json.dumps(dict(build, units=self.toolchain["aot_compilations"])))
        self.assertIn("compiler command", self.errors())
        for incomplete in (["cc"], ["<redacted-local-path>"], ["cc", "input"]):
            unit_c["cmd"] = incomplete
            build_file.write_text(json.dumps(dict(build, units=self.toolchain["aot_compilations"])))
            self.assertIn("compiler command", self.errors())
        unit_c["cmd"] = command
        units = self.toolchain["aot_compilations"]
        portable = units["Portable"]["cmd"]
        for bad in (units["Native"]["cmd"], portable[:1] + portable[2:], portable[:-1] + ["wrong"]):
            units["Portable"]["cmd"] = bad
            build_file.write_text(json.dumps(dict(build, units=units)))
            self.assertIn("compiler command", self.errors())
        units["Portable"]["cmd"] = portable
        for value in (None, 123, "", "  ", "<redacted-local-path>", " <redacted-local-path> "):
            self.toolchain["aot_compilations"]["C"]["compiler"] = value
            self.toolchain["compilers_and_tools"]["c_compiler"] = value
            build_file.write_text(json.dumps(dict(build, units=self.toolchain["aot_compilations"])))
            self.assertIn("compiler identity", self.errors())
        self.toolchain["aot_compilations"]["C"]["compiler"] = "cc"
        self.toolchain["compilers_and_tools"]["c_compiler"] = "cc"
        for unit, compiler in (("Native", None), ("Portable", "other"), ("ScalarStore", 123)):
            metadata = self.toolchain["aot_compilations"][unit]
            metadata["compiler"] = compiler
            build_file.write_text(json.dumps(dict(build, units=self.toolchain["aot_compilations"])))
            self.assertIn("compiler identity", self.errors())
            metadata["compiler"] = "c++"
        for change in (dict(cpu="other"), dict(arch="arm64"), dict(cases=["c00"])):
            build_file.write_text(json.dumps(dict(build, **change)))
            self.assertIn("AOT build", self.errors())
        build_file.write_text(json.dumps(build))
        path = self.raw / "aot.jsonl"
        lines = path.read_text().splitlines()
        lines[0] = json.dumps(dict(json.loads(lines[0]), compile_unit_us=50))
        path.write_text("\n".join(lines))
        self.rebuild()
        self.inv["runner_argv"].append("--lookup-only")
        self.assertIn("AOT compilation unit", self.errors())
        for value in (-1, "20", False, float("inf")):
            lines[0] = json.dumps(dict(json.loads(lines[0]), compile_unit_us=value))
            path.write_text("\n".join(lines))
            self.assertIn("invalid compile_unit_us", self.errors())

    def test_full_capture_requires_invoked_online_backends(self):
        self.prepare_lookup("macOS")
        self.inv.pop("runner_argv")
        self.assertIn("runner_argv", self.errors())
        self.inv["runner_argv"] = []
        self.assertIn("runner_argv", self.errors())
        self.inv["runner_argv"] = ["run.py"]
        self.sub["llvm_mcjit_enabled"] = self.toolchain["compilers_and_tools"]["llvm_mcjit_enabled"] = True
        self.inv["online_llvm_stage_cmd"] = ["online", "<fixtures>", "0", str(len(self.cases) - 1), "llvm"]
        self.inv["online_rawdog_stage_cmd"] = ["online", "<fixtures>", "0", str(len(self.cases) - 1), "raw"]
        self.inv["extra_stage_cmd"][-2] = "bench"
        records = []
        for f in self.cases:
            n = f["n"]
            timed = dict(status="ok", queries=8 * n, samples_ns=list(range(100, 109)))
            for tier in ("C_Portable_Scalar", "C_Portable_BatchPrefetch"):
                records.append(dict(timed, id=f["id"], tier=tier, width=1, isa="scalar",
                                    jit_state=0, lanes=0, is_vector=False))
            for width in (1, 4, 8, 16):
                for tier in (("RawDog_Scalar_API", "LLVM_MCJIT_Scalar") if width == 1
                             else ("RawDog_SIMD", "LLVM_MCJIT_Batch")):
                    records.append(dict(id=f["id"], tier=tier, width=width, status="unsupported", rc="0xE0040230",
                                        isa="scalar" if width == 1 else "auto", jit_state=0, lanes=0, is_vector=False))
            bits = 16 if f["bits"] == 16 and f["elements"] <= 65536 else 32
            scalar = dict(timed, tier="HashKeys", graph=f["graph"], fixture=f["fixture"], n=n,
                          bits=f["bits"], hash=f["hash"], vertex_bits=bits, width=1, isa="Scalar",
                          is_vector=False, queries=((500_000 + n - 1) // n) * n)
            with (self.raw / "extra.jsonl").open("a") as output:
                output.write("\n" + json.dumps(scalar))
        path = self.raw / "online.jsonl"
        path.write_text("\n".join(map(json.dumps, records)))
        self.rebuild(legacy=True)
        self.assertEqual(self.errors(), "")
        extra = self.raw / "extra.jsonl"
        original = extra.read_text()
        self.inv["online_llvm_stage_cmd"][-2] = "0"
        self.assertIn("driver commands", self.errors())
        self.inv["online_llvm_stage_cmd"][-2] = str(len(self.cases) - 1)
        pilot = json.loads(original.splitlines()[0])
        extra.write_text(json.dumps(dict(pilot, compile_warm_us=25, compile_cold_us=10)))
        self.assertIn("compilation fields", self.errors())
        failed = dict(pilot, tier="CompactPilot_RawDog", status="unsupported", width=16,
                      isa="AVX2", is_vector=None, reason="PH_E_NOT_IMPLEMENTED")
        del failed["queries"], failed["samples_ns"]
        for change, error in ((dict(reason="failed"), "unsupported pilot"),
                              (dict(rc="0x8007000E"), "status fields"),
                              (dict(compile_samples_us=[1, 2]), "compilation fields")):
            extra.write_text(original + "\n" + json.dumps(dict(failed, **change)))
            self.assertIn(error, self.errors())
        vector = dict(scalar, width=8, isa="AVX2", is_vector=True)
        extra.write_text(original + "\n" + json.dumps(vector))
        self.assertIn("CompactPilot_RawDog", self.errors())
        extra.write_text(original + "\n" + json.dumps(dict(vector, width=4, isa="NEON")))
        self.assertIn("incompatible", self.errors())
        wide = []
        for line in original.splitlines():
            row = json.loads(line)
            if row["tier"] == "CompactPilot_C_Prefetch":
                row["tier"] = "CompactPilot_RawDog"
            wide.append(dict(row, width=16, isa="AVX-512", is_vector=True))
        extra.write_text(original + "\n" + "\n".join(map(json.dumps, wide)))
        self.assertIn("AVX2", self.errors())
        extra.write_text(original)
        for change in (dict(rc="0x8007000E"), dict(jit_state=31)):
            path.write_text(json.dumps(dict(records[-1], **change)))
            self.assertIn("invalid unsupported record", self.errors())
        api = dict(timed, id=f["id"], tier="RawDog_Scalar_API", width=1, isa="scalar", jit_state=9,
                   lanes=0, is_vector=False, compile_cold_us=40, compile_warm_us=15, compile_samples_us=[40, 20, 10, 15])
        batch = dict(api, tier="RawDog_Emitted_Scalar_Batch", compile_cold_us=41, compile_samples_us=[41, 20, 10, 15])
        path.write_text("\n".join(map(json.dumps, [api, batch])))
        self.assertIn("conflicting scalar JIT", self.errors())
        records[-1] = dict(timed, id=f["id"], tier="LLVM_MCJIT_Batch", width=16,
                           isa="LLVM", jit_state=3, lanes=0, is_vector=True, compile_cold_us=40,
                           compile_warm_us=15, compile_samples_us=[40, 20, 10, 15])
        path.write_text("\n".join(map(json.dumps, records)))
        self.rebuild(legacy=True)
        self.assertEqual(self.errors(), "")
        records[-1]["compile_warm_us"] = 10
        path.write_text("\n".join(map(json.dumps, records)))
        self.rebuild(legacy=True)
        self.assertIn("JIT compilation samples", self.errors())
        path.write_text("\n".join(map(json.dumps, records[:-1])))
        self.assertIn("LLVM_MCJIT", self.errors())
        records[-1]["status"] = "error"
        path.write_text("\n".join(map(json.dumps, records)))
        self.assertIn("status", self.errors())

    def test_scalar_and_simd_evidence(self):
        case = self.cases[0]
        row = dict(tier="HashKeys", isa="Scalar", width=1, is_vector=False, vertex_bits=16)
        validator.check_dispatch(row, case, "test")
        for change in ({"width": 8, "is_vector": True}, {"vertex_bits": 32}):
            with self.assertRaisesRegex(ValueError, "HashKeys"):
                validator.check_dispatch(dict(row, **change), case, "test")
        row = dict(tier="RawDog_SIMD", isa="NEON", width=16, lanes=4, is_vector=True, jit_state=31)
        validator.check_dispatch(row, case, "test")
        with self.assertRaisesRegex(ValueError, "RawDog"):
            validator.check_dispatch(dict(row, isa="AVX512"), case, "test")

    def test_inconsistent_jit_dispatch(self):
        for tier, claims in (
            ("C_Portable_Scalar", dict(width=1, isa="scalar", is_vector=True, jit_state=0, lanes=0)),
            ("AOT_C_Shared", dict(width=1, isa="native", is_vector=True)),
            ("LLVM_MCJIT_Scalar", dict(width=1, isa="scalar", is_vector=True, jit_state=3, lanes=0)),
            ("LLVM_MCJIT_Batch", dict(width=4, isa="LLVM", is_vector=True, jit_state=0, lanes=0)),
            ("RawDog_Emitted_Scalar_Batch", dict(width=1, isa="scalar", is_vector=False, jit_state=0, lanes=0)),
            ("CompactPilot_RawDog", dict(width=16, isa="NEON-staging", is_vector=True)),
            ("CompactPilot_C_Prefetch", dict(width=16, isa="Scalar", is_vector=True)),
        ):
            with self.subTest(tier=tier), self.assertRaises(ValueError):
                validator.check_dispatch(dict(tier=tier, **claims), {}, "test")

    def test_cmake_compiler_metadata(self):
        self.prepare()
        self.toolchain["cmake_configuration"] = {"c_compiler": None, "cxx_compiler": "GNU 13"}
        self.assertEqual(self.errors(), "")
        for value in ("invalid", {"c_compiler": 123}, {"cxx_compiler": []}):
            with self.subTest(value=value):
                self.toolchain["cmake_configuration"] = value
                self.assertIn("cmake_configuration", self.errors())

    def test_malformed_metadata_and_jsonl(self):
        self.prepare()
        for invalid in (None, [], "invalid"):
            with self.subTest(invalid=invalid):
                self.toolchain["benchmark_invocations"] = invalid
                self.assertIn("benchmark_invocations", self.errors())
                self.toolchain["benchmark_invocations"] = self.inv
                (self.raw / "extra.jsonl").write_text(json.dumps(invalid))
                self.assertIn("extra.jsonl:1", self.errors())
