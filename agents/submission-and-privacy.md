# Submission Layout, Privacy Check, & Pull Request Guide

Read this guide before committing or pushing benchmark results.

---

## 1. Directory & File Layout

Every benchmark run lives under a deterministic 3-level path inside `data/`:

```text
data/<platform-slug>/<github-username>/<YYYYMMDD-os-arch-ph_short8>/
├── submission.json     # Canonical run metadata, exact 40-char PerfectHash git SHA, & manifest SHA-256
├── toolchain.json      # Full compiler versions, CMake -D flags, target compile flags, AOT flags, & CLI invocations
├── hardware.json       # Sanitized CPU/OS/cache/core-count metadata (zero PII!)
├── results.csv         # Normalized per-case median, Q1, Q3, min ns/key & Gkeys/s
└── raw/
    ├── aot-build.json  # Compiler versions, exact flags, & whole-unit AOT compile timings (paths scrubbed)
    ├── aot.jsonl       # Raw 9-sample nanosecond arrays for C++17 / C11 / Rust AOT tiers
    ├── online.jsonl    # Raw 9-sample nanosecond arrays + cold/warm JIT us for RawDog & LLVM
    └── extra.jsonl     # Raw 9-sample nanosecond arrays for SIMD HashKeys & CompactPilot
```

### Slug Naming Conventions (`<platform-slug>`)
`scripts/normalize_slug.py` produces lowercase kebab-case CPU/platform slugs:
- Apple Silicon: `apple-m1`, `apple-m1-max`, `apple-m2-ultra`, `apple-m3-max`, `apple-m4`, `apple-m4-pro`, `apple-m4-max`, `apple-m5`, `apple-m5-max`, `apple-m5-ultra`
- AMD x86_64: `amd-ryzen-9-9950x`, `amd-threadripper-pro-7975wx`, `amd-epyc-9575f`
- Intel x86_64: `intel-core-i9-14900k`, `intel-core-ultra-9-285k`, `intel-xeon-w-2275`, `intel-xeon-platinum-8570`
- ARM64: `nvidia-grace-neoverse-v2`, `aws-graviton4-neoverse-v2`, `arm-cortex-x925-gb10`, `arm-cortex-a725-gb10`, `qualcomm-snapdragon-x-elite`, `arm-cortex-a76-bcm2712`

Multiple contributors with the same CPU (e.g. two colleagues both running `apple-m4-max`) coexist cleanly under `data/apple-m4-max/<user1>/...` and `data/apple-m4-max/<user2>/...` with zero merge conflicts in `data/<slug>/`!

---

## 2. Privacy & Confidentiality Rules (Mandatory)

Before committing:
1. **Never commit confidential or pre-production hardware**: Only submit results from commercially announced, publicly shipping hardware.
2. **Never commit PII or private host details**: `hardware.json`, `submission.json`, and `raw/*` must **never** contain local machine hostnames, internal corporate domains, local OS usernames (`/Users/jane`, `/home/bob`, `C:\Users\jane`), email addresses, MAC addresses, or hardware serial numbers.
3. **Run the automated validator & leaderboard check**:
   ```bash
   python3 scripts/validate_submission.py
   python3 scripts/rebuild_leaderboard.py
   python3 scripts/rebuild_leaderboard.py --check
   ```
   Both commands must exit with code `0`.

---

## 3. Opening the Pull Request

1. Create a descriptive branch:
   ```bash
   git checkout -b results/<platform-slug>-<github-username>
   ```
2. Stage only your `data/<platform-slug>/<github-username>/...` directory plus the regenerated `data/leaderboard.{json,csv}` and `README.md`:
   ```bash
   git status
   git add data/ README.md
   git commit -m "Add <CPU Display Name> (<OS> <Arch>) benchmark results (@<github-username>)"
   ```
3. Push and open a PR using GitHub CLI (`gh`):
   - If the user does not have direct push access to `tpn/perfecthash-benchmarks`, fork and push cleanly with `gh repo fork tpn/perfecthash-benchmarks --remote=true` and open the PR against `tpn/perfecthash-benchmarks:main`:
   ```bash
   gh pr create --repo tpn/perfecthash-benchmarks \
     --title "Add <CPU Display Name> (<OS> <Arch>) results (@<github-username>)" \
     --body "Automated PerfectHash benchmark submission generated via \`AGENTS.md\` and verified with \`scripts/validate_submission.py\`."
   ```
