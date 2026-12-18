# Benchmark Submissions (`data/`)

Results are organized by normalized CPU/platform slug, contributor GitHub handle, and dated OS/architecture run directory:

```text
data/<platform-slug>/<github-username>/<YYYYMMDD-os-arch>/
├── submission.json
├── hardware.json
├── results.csv
└── raw/
    ├── aot-build.json
    ├── aot.jsonl
    ├── online.jsonl
    └── extra.jsonl
```

Run `python3 scripts/validate_submission.py` and `python3 scripts/rebuild_leaderboard.py` after adding or updating any run directory.
