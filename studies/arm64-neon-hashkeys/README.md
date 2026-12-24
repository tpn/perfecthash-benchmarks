# ARM64 NEON vertex-pair generation on DGX Spark

[PerfectHash #193](https://github.com/tpn/perfecthash/pull/193) changed the
solver loop that turns a batch of 32-bit keys into pairs of graph vertices.
The [paired results](summary.md) cover 48 fixtures on four cores of a
retail NVIDIA DGX Spark (GB10) running Linux. The new loop was faster in
all 48 cases on both Cortex-X925 cores. On both Cortex-A725 cores, three
MultiplyShiftRX FastRange cases slowed down.

These are single-threaded, warm `GraphHashKeys_NEON` timings. Building a
table and looking up keys in a finished table involve additional work.
This study stays separate from the [lookup leaderboard](../../README.md).

## Replay the measurements

From the repository root, run these commands with Python 3.10 or later.
The first prints the tables. The second validates the input and compares
the generated report, including the CSV digest, with [summary.md](summary.md).

```sh
python3 -B studies/arm64-neon-hashkeys/analyze.py
python3 -B studies/arm64-neon-hashkeys/analyze.py --check
python3 -B -m unittest discover -s studies/arm64-neon-hashkeys
```

The 48 historical identities come from the [original manifest](https://github.com/tpn/perfecthash-benchmarks/blob/1549906053fe8137d529dd55ad23f32e36ebf5a0/harness/manifest/manifest.json)
with digest `3f1f749b959538c39dbe1c580849f0e8a4fcb695e0a10f430677879331c32840`.
The replay reads [samples.csv](samples.csv) and the
[archived identities](../../harness/manifest/historical-identities.json) with SHA-256
`4fbc3f7ba0f4f38bbce1b4f6dfeb5aa11cc2e65b3a094fc077acdd35a949be7b`.
It needs no ARM hardware. The original timings came from a separate
paired driver. The standard suite runs one revision at a time.

## What ran

The driver linked two copies of `src/PerfectHash/GraphNeon.c` with distinct
symbol names in one process. Both used the merge revision's headers and
support library, a Release build, and RawDog enabled. Only the solver
implementation varied between A and B.

- **A** used the [first parent](https://github.com/tpn/perfecthash/blob/e4534badf3312d8ea422e9e597b68fb07934cae2/src/PerfectHash/GraphNeon.c)
  `e4534badf3312d8ea422e9e597b68fb07934cae2`.
- **B** used the [merge](https://github.com/tpn/perfecthash/blob/ca03b8ccd5edf35497c3cecf240fe3545202e1de/src/PerfectHash/GraphNeon.c)
  `ca03b8ccd5edf35497c3cecf240fe3545202e1de`.

GCC 13.3.0 compiled both copies with
`-O3 -DNDEBUG -std=gnu11 -fPIC -fno-omit-frame-pointer -march=native`.
The driver pinned a single thread to each selected logical CPU in turn.
CPUs 0 and 10 were Cortex-A725 cores. CPUs 5 and 15 were Cortex-X925 cores.

The driver checked scalar vertex pairs against the saved table and
expected indices. It ran A once and B twice to verify NEON dispatch and
output parity and to populate the generated loop cache. One warm-up
placement and nine measured placements followed. The driver compared the
output after each timed side byte for byte with the scalar reference.

Each placement advanced the destination by 128 KiB in separate 4 KiB-aligned
buffers with a 64 KiB offset on the second side. Each timed side ran
complete passes over the input in its original order until it reached
at least 500,000 keys.

## How to read the data

Each row records one timed side. The file contains 3,456 AB observations
and 864 same-code observations.

- `processor`, `cpu`, `mode` and `case` identify a comparison. The 48 AB
  cases are `c00` through `c47`. The AA and BB controls compare each
  implementation against itself on `c07`, `c19`, `c24`, `c25`, `c31` and `c43`.
- `placement` runs from 0 to 8. `step` gives execution order. `side` indexes
  the letters in `mode` starting at zero. Every odd placement reverses
  execution order, including the controls.
- `elapsed_ns / keys` gives ns/key. For each case, divide the median
  for side 0 by the median for side 1. The 48-case and Classic 16 columns
  give equally weighted geometric means of these ratios. Classic 16 covers
  six hashes on two 31,016-key inputs. AA and BB show the median ratio
  across their six cases. Ratios near one indicate similar performance
  on the two sides of the same-code test.
- `rawdog` records whether that side used generated NEON code. Both
  `c24` (MultiplyShiftR) and `c25` (MultiplyShiftRX) used static code on
  31,016 uniform keys and 65,536 vertices. FastRange cases `c07` and
  `c19` use the same keys and seeds with different assignment widths.
  Both write 32-bit vertices, as does `c43`. Case `c31` writes 16-bit
  vertices.
- `cpu_before` and `cpu_after` identify the executing logical processor.
  `mhz_before` and `mhz_after` record OS frequency reports outside the timer.
  The driver sampled `sched_getcpu` and the corresponding CPU's
  `scaling_cur_freq` in kHz divided by 1,000 around a `CLOCK_MONOTONIC`
  timing interval. Every reading was 2,808 MHz on Cortex-A725 or 3,900 MHz
  on Cortex-X925. Equal readings cannot rule out changes during a sample.
