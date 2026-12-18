# Benchmark Submissions (`data/`)

Results are organized by normalized CPU/platform slug, contributor GitHub handle, and dated OS/architecture run directory:

```text
data/<platform-slug>/<github-username>/<YYYYMMDD-os-arch-ph_short8>/
├── submission.json
├── toolchain.json
├── hardware.json
├── results.csv
└── raw/
    ├── aot-build.json
    ├── aot.jsonl
    ├── online.jsonl
    └── extra.jsonl
```

Top-level rollups (`data/leaderboard.{json,csv}` for the best run per platform/OS and `data/all_runs.{json,csv}` for all longitudinal runs across commits and compilers) are regenerated automatically by `python3 scripts/rebuild_leaderboard.py`.
