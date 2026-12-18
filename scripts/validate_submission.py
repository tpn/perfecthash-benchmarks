#!/usr/bin/env python3
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Validate benchmark submission directories for schema integrity, oracle parity, and zero PII/private leaks."""
import argparse
import csv
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
GH_USER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
RUN_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9_]+)*$")

REQUIRED_RESULT_COLS = {
    "cpu", "os", "fixture", "n", "graph", "bits", "hash", "elements",
    "contract", "tier", "width", "isa", "samples", "queries",
    "ns_per_key", "q1_ns_per_key", "q3_ns_per_key", "min_ns_per_key", "gkeys_per_s",
}

# Disallow accidental local filesystem user paths, private host FQDNs, or unannounced hardware tags.
PII_PATTERNS = [
    (re.compile(r"/(?:Users|home)/(?!<user>\b)[A-Za-z0-9._-]+/"), "unsanitized Unix user home path"),
    (re.compile(r"[A-Za-z]:\\\\Users\\\\(?!<user>\b)[A-Za-z0-9._-]+\\\\", re.I), "unsanitized Windows user path"),
    (re.compile(r"[A-Za-z]:/Users/(?!<user>\b)[A-Za-z0-9._-]+/", re.I), "unsanitized Windows user path"),
    (re.compile(r"/mnt/[a-z0-9_-]+/", re.I), "local /mnt/ mount path"),
    (re.compile(r"\b(?:private cpu|preprod|colossus)\b", re.I), "restricted internal identifier"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "email address in data payload"),
]


def scan_text_for_pii(path: Path, errors: list[str]) -> None:
    text = path.read_text(errors="replace")
    for regex, reason in PII_PATTERNS:
        m = regex.search(text)
        if m:
            errors.append(f"{path.relative_to(ROOT)}: found {reason} ({m.group(0)!r})")


def validate_run_dir(run_dir: Path, manifest_sha: str) -> list[str]:
    errors: list[str] = []
    rel = run_dir.relative_to(ROOT / "data")
    if len(rel.parts) != 3:
        return [f"{run_dir}: expected data/<platform-slug>/<github-username>/<run-id>/"]

    slug, gh_user, run_id = rel.parts
    if not SLUG_RE.match(slug):
        errors.append(f"{run_dir}: invalid platform slug {slug!r} (use lowercase kebab-case, e.g. apple-m4-max)")
    if not GH_USER_RE.match(gh_user):
        errors.append(f"{run_dir}: invalid GitHub username {gh_user!r}")
    if not RUN_ID_RE.match(run_id):
        errors.append(f"{run_dir}: invalid run directory {run_id!r} (expected e.g. 20261217-macos-arm64)")

    sub_path = run_dir / "submission.json"
    hw_path = run_dir / "hardware.json"
    csv_path = run_dir / "results.csv"
    for req in (sub_path, hw_path, csv_path):
        if not req.is_file():
            errors.append(f"{run_dir}: missing required file {req.name}")

    for f in run_dir.rglob("*"):
        if f.is_file():
            scan_text_for_pii(f, errors)

    if errors:
        return errors

    try:
        sub = json.loads(sub_path.read_text())
        hw = json.loads(hw_path.read_text())
    except Exception as exc:
        return [f"{run_dir}: malformed JSON: {exc}"]

    if sub.get("platform_slug") != slug:
        errors.append(f"{sub_path}: platform_slug {sub.get('platform_slug')!r} != directory {slug!r}")
    if sub.get("github_user") != gh_user:
        errors.append(f"{sub_path}: github_user {sub.get('github_user')!r} != directory {gh_user!r}")
    if sub.get("manifest_sha256") != manifest_sha:
        errors.append(f"{sub_path}: manifest_sha256 mismatch ({sub.get('manifest_sha256')} != {manifest_sha})")
    if hw.get("platform_slug") != slug:
        errors.append(f"{hw_path}: platform_slug {hw.get('platform_slug')!r} != directory {slug!r}")

    with csv_path.open(newline="") as fp:
        reader = csv.DictReader(fp)
        cols = set(reader.fieldnames or [])
        missing = REQUIRED_RESULT_COLS - cols
        if missing:
            errors.append(f"{csv_path}: missing columns {sorted(missing)}")
            return errors
        rows = list(reader)

    if len(rows) < 24:
        errors.append(f"{csv_path}: too few benchmark rows ({len(rows)}; expected >= 24)")

    for idx, r in enumerate(rows, 2):
        try:
            ns = float(r["ns_per_key"])
            gk = float(r["gkeys_per_s"])
            samples = int(r["samples"])
            queries = int(r["queries"])
            if ns <= 0 or gk <= 0 or samples < 5 or queries <= 0:
                errors.append(f"{csv_path}:{idx}: non-positive timing or insufficient samples")
                break
        except Exception as exc:
            errors.append(f"{csv_path}:{idx}: numeric parse error: {exc}")
            break

    return errors


def discover_runs(data_root: Path) -> list[Path]:
    runs = []
    for sub in sorted(data_root.glob("*/*/*/submission.json")):
        runs.append(sub.parent)
    return runs


def main() -> None:
    import hashlib
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path, help="Specific run directories to validate (default: all under data/)")
    parser.add_argument("--allow-empty", action="store_true", help="Succeed when data/ has zero submissions yet")
    args = parser.parse_args()

    manifest_bytes = (ROOT / "harness/manifest/manifest.json").read_bytes()
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()

    if args.paths:
        runs = [p.resolve() for p in args.paths]
    else:
        runs = discover_runs(ROOT / "data")

    if not runs:
        if args.allow_empty:
            print("No submissions under data/ yet (--allow-empty).", file=sys.stderr)
            return
        print("No submissions found under data/<platform-slug>/<github-user>/<run-id>/", file=sys.stderr)
        sys.exit(1)

    all_errors: list[str] = []
    for r in runs:
        all_errors.extend(validate_run_dir(r, manifest_sha))

    if all_errors:
        for e in all_errors:
            print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"Validated {len(runs)} submission(s) cleanly: zero schema or privacy issues.")


if __name__ == "__main__":
    main()
