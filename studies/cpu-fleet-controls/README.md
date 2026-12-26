# CPU latency changes under matched builds

Only **one of 17** public alerts stayed above +4% with the same build
options on both revisions. EPYC 9575F RawDog scalar lookup had a higher
median than on December 18. A smaller set of portable C cases on that CPU
also slowed down. The December 24 alerts were all within 1% in matched
builds. Several reappeared when we changed compiler targets or drivers.

These are follow-up experiments on [the December CPU results](https://github.com/tpn/perfecthash-benchmarks/pull/10).
The [paired tables](summary.md) show all original pass medians, both run
orders, within-arm repeats and case counts. Positive numbers indicate
higher latency. The follow-up leaves the submissions and leaderboard
unchanged.

## EPYC 9575F against December 18

**RawDog scalar (05).** In the paired comparisons, median latency rose
16.58% and 19.45% on two different machines. All six blocks on each
machine exceeded +4%. Of the 36 common cases, 35 exceeded +4% in both
orders on each machine, with 34 in common. Classic and FastRange cases
both contributed.

With a byte-identical executable and revision-specific setup helpers the
increase was +16.52% (+13.41% AB, +19.70% BA). Five relinks of the
candidate changed the median by less than 0.04% each. They moved the
caller, restored the older hot loop and call target addresses or changed
the placement of two wrapper functions. These interventions do not
explain the observed gap. A separate inspection found the same emitted
scalar code for all 36 inputs across the three revisions after normalizing
assigned-table addresses and verifying the FastRange bank offset.

The **mean** tells a different part of the story. With one caller, 213
of 3,888 December 18 samples took more than twice their own slot median.
None of the candidate samples did. Including every sample, mean latency
rose 1.74%, from 3.481 to 3.541 ns/key. The two matched runs gave +3.64%
and +2.47% by the same measure. These are lookup times. They exclude
table setup and JIT compilation.

**Portable C scalar (03).** The overall medians were +1.43% and +1.50%.
Four 32-bit ClassicPow2 HologramWorld cases exceeded +4% in both orders
on both machines. They also did so with the same executable. The median
for the other cases does not describe these four.

| Case | Matched | Second machine | Same caller | Same caller, blocks over +4% |
|---|---:|---:|---:|---:|
| `c14` | +6.69% | +6.57% | +6.33% | 5/6 |
| `c15` | +6.65% | +6.49% | +6.60% | 6/6 |
| `c16` | +7.70% | +6.51% | +6.49% | 6/6 |
| `c17` | +6.34% | +6.65% | +10.26% | 5/6 |

The size of the effect on `c14` and `c17` is less stable. The December
18 same-arm changes were +5.16% and −3.27% with one caller. All four
cases were within 0.1% of December 24 on both machines.

### Where the RawDog median moved

A comparison of [7c8e2139](https://github.com/tpn/perfecthash/commit/7c8e213994859d743aec52621221e29ea2a8186c)
with its parent isolates a large step between December 18 and 24. That
commit deferred Unix worker creation and changed how single-worker solves
run. All four revisions in these comparisons used the same executable.

| RawDog scalar, earlier to later | Paired | AB | BA | Typical absolute repeat | Cases over +4% in both orders |
|---|---:|---:|---:|---:|---:|
| December 18 to parent | +4.96% | +2.39% | +5.33% | 9.50% | 9/36 |
| Parent to worker change | +18.90% | +18.62% | +23.37% | 3.93% | 36/36 |
| Worker change to December 25 | −5.25% | −5.21% | −5.26% | 0.12% | 0/36 |

All six blocks across the commit increased by more than 18%. Mean lookup
time grew 4.54%. Samples exceeding twice their slot median fell from 217
to zero. Across the same comparison the median time for a whole slot
**fell from 3.548 to 1.917 seconds**, including setup, both scalar tiers,
verification and teardown. Median voluntary context switches fell from
94,008 to one per child process.

The lookup penalty belongs to a revision that also reduced total runtime
for this job. The old setup joins its workers before returning the table.
Process totals cannot establish that worker activity interrupted a timed
lookup. The earlier comparison is noisy, and the later one recovers some
of the loss. These results support investigating the timing distribution
before changing the worker implementation. They do not establish the
microarchitectural cause.

The portable C median across the commit rose only 0.30%. Among
`c14`–`c17`, only `c15` exceeded +4% in both orders in this particular
comparison. The worker change alone does not explain the four-case pattern.

## The remaining December 18 alerts

- **Cortex-X925, LLVM scalar (02).** The matched change was +0.07%.
  Changing only the historical driver and case metadata moved the median
  +3.91% on the same D library. Including N raised that contrast to +5.05%.
  With both revisions on the current driver and full width order it was
  +1.04%. The historical driver comparison explains much of the alert.
  At three fixed table offsets, all 72 MCJIT code comparisons across D, P
  and N matched after accounting for the table address. Varying the offset
  changed code in all 24 cases. This shows address sensitivity without
  identifying a specific historical address as the cause.
- **W-2275, portable C++ scalar (01).** The matched executable text
  sections were identical. The median was −0.18%, compared with a 3.18%
  typical absolute repeat change. The original drivers and case sets
  gave +0.32% on the common subset.
- **EPYC 9575F, LLVM scalar (04).** The two placements gave −0.19%
  and −0.20%. All 24 normalized scalar instruction streams matched
  across D, P and N in a separate inspection.

## December 24 comparisons

**The x8 penalty follows how the Online library was compiled.** Tests
06, 11, 12, 16 and 17 showed less than 0.4% change with matched targets.
Holding N fixed and changing the compiler target reproduced a 4.65–6.88%
cost. The controls below change one library at a time on N. Each entry
is the median percentage change in latency.

| CPU | Change Online target | Change LLVM plugin target |
|---|---:|---:|
| 7975WX, Linux | +5.35% | +0.16% |
| i9-11950H | +7.76% | −0.04% |
| W-2275 | +5.01% | +0.34% |
| Xeon 6980P, second placement | +6.14% | −0.01% |
| EPYC 9754, second placement | +4.87% | −0.07% |

The x8 label names a requested batch width. On the first three CPUs the
driver recorded a valid binding with the vector flag clear at x8. On the
W-2275 the x16 flag was set. Swapping just the JIT interface translation
unit moved x8 on all three CPUs. This narrows the area to investigate.
Treat the SLP experiment as a diagnostic, since changing compiler passes
also changes code placement. Compare both compiler targets before changing
the defaults.

On the W-2275 a full-width replay gave +0.03% at x8 with matched builds
and +4.32% with mixed builds. **The x16 alert (13) did not reproduce.**
The corresponding results were −0.14% and +0.72%.

**Windows (07–10) showed large run-to-run variation.** The four matched
medians ranged from −0.70% to +1.00%. All four reversed-order medians
were between −0.55% and −0.15%. The portable executable differed only
in two timestamp fields. All ten inspected Pilot routines matched after
address normalization. The 10M-key AVX2 case exceeded 6 ns/key in 7 of
24 slots in the initial test and 7 of 24 with the *same executable* under
both labels. Portable batch case `c44` moved +4.63%, +0.07% and −3.87%
in the initial, reversed and identical-binary comparisons respectively.

**EPYC 9575F scalar (14–15).** The original December 24 and 25 binaries
reproduced both alerts on the original CPU. Changing just the archived
driver reproduced the cost in both orders. All six block medians
exceeded +4%. With the December 25 driver fixed, the library change was within
0.04% for both tiers.

| Full online order | LLVM scalar | RawDog scalar |
|---|---:|---:|
| Original P to original N | +7.62% | +5.50% |
| Change driver only, keep original P libraries | +7.70% | +5.56% |
| Change libraries only, keep original N driver | −0.03% | +0.00% |
| Change target-matched libraries, keep original N driver | +0.03% | +0.02% |

The [P runner](https://github.com/tpn/perfecthash-benchmarks/tree/78863e61ef1e2a725aa5e6d870a097cf1039b37a)
and N runner had identical `online.cpp` and `meta.c` sources. The
archived P driver was compiled without a processor target. The N driver
used `-march=znver4`. Its scalar loop was 45 bytes starting at `0x5f30`,
compared with 39 bytes at `0x5ec0` for P. Both the instructions and
placement changed. This test identifies the driver binary as the
source of the difference in the archived comparison. It does not isolate
a particular instruction or prove a cache-line effect.

With a filtered driver on N, using the processor target on both driver
and libraries gave −7.08% for LLVM and −5.26% for RawDog. That experiment
changes the code around the timed loop. The opposite signs show why a
filtered replay alone can misdiagnose the original alert.

For future comparisons keep the driver, inputs, compiler target and
tier order fixed. When any of them changes, run both old and new builds
on the same CPU and preserve an identical-binary repeat.

## How to reproduce the analysis

Run these commands in this directory with Python 3.10 or newer. The analysis
uses the standard library. The CSVs carry the timing observations needed to
recompute every row in [the tables](summary.md).

```sh
python3 analyze.py --check
python3 -m unittest discover
python3 analyze.py --cases 03 matched
python3 analyze.py --cases 05 same-caller
```

`targets.csv` records the original two screening medians for context. The
original screen flagged the same CPU, platform, tier, width and instruction
set when the median latency increase exceeded 4% on both passes.
`samples.csv` gives the test, experiment, block, slot, arm, fixture, query
count and nine elapsed times in nanoseconds. CHM IDs map to the
[fixture manifest](../../harness/manifest/manifest.json). Pilot rows use
fixture names. The 72 rows in `worker_slots.csv` give elapsed seconds and
the child process's voluntary and involuntary context switches for the
same slots used in tests 03 and 05. Checksums assume UTF-8 with LF endings.

For each fixture and slot, divide the median of nine timed samples by the
query count. Each experiment has three ABBA and three BAAB blocks.
Within each block, compare slots 0 and 1, then 2 and 3. For both orders
the result is `100 × (B / A − 1)`. Take the median of the 12 paired changes
per fixture, then the median across fixtures with equal weight. The AB and
BA columns keep the six observations of each order separate.

- AA and BB compare the later execution to the earlier execution of the
  **same arm** in each block. The absolute repeat column takes the median
  of the 12 absolute within-arm changes per fixture, then across fixtures.
- The block count compares the geometric means of each arm's two slots,
  taking the median percentage across fixtures in that block. The case
  count requires **both** order medians for that case to exceed 4%.
- These are descriptive checks. Fixtures share processes, CPU state and
  code. A block is the unit of repetition. The nine inner samples and the
  fixtures do not provide independent replicates for significance tests.
  A small group median can coexist with a repeatable individual slowdown.

## What ran

| Label | Revision |
|---|---|
| D, December 18 | [ca03b8ccd5edf35497c3cecf240fe3545202e1de](https://github.com/tpn/perfecthash/commit/ca03b8ccd5edf35497c3cecf240fe3545202e1de) |
| P, December 24 | [6324224d50887e5610f21468250ffb92d7a92d80](https://github.com/tpn/perfecthash/commit/6324224d50887e5610f21468250ffb92d7a92d80) |
| N, December 25 | [4b9f128ae7c4578dacff03708f8b33682287d42c](https://github.com/tpn/perfecthash/commit/4b9f128ae7c4578dacff03708f8b33682287d42c) |
| Fixed runner | [10d35c5895f6584ecdbc0f8e09ad5230ef8bbb35](https://github.com/tpn/perfecthash-benchmarks/tree/10d35c5895f6584ecdbc0f8e09ad5230ef8bbb35) |

`matched` uses D for tests 01–05 and P for 06–17 as A. B is N. The
`pre-fix` rows use P as A. Each slot launches fresh pinned processes.
Builds use the same compiler and options within a matched pair. Main
online runs filter the fixed harness to the selected tiers and widths.
For D's ABI 2, the harness uses the older seed call with zero initial
resizes, checks ABI 2 and omits the unavailable attempt-limit setter.
The lookup loop and output oracle stay the same. Checks include table
identity, query counts and per-key outputs. Only comparable cases enter
the statistics.

- D comparisons use the 36 CHM cases with identical input, assigned and
  expected bytes. Four changed FastRange tables (`c10`, `c11`, `c22`,
  `c23`) are excluded. LLVM covers the 24 ClassicPow2 cases.
- P comparisons use 40 CHM cases, 24 for LLVM or five Pilot sizes.
  Test 03 keeps its 36 cases for all controls. In test 01 the portable
  AOT driver compiles generated headers directly, so changing the
  PerfectHash shared library cannot affect that executable.
- The historical drivers predate per-sample CPU telemetry. They ran
  under OS affinity. Newer drivers also check sample endpoints. Frequency
  readings at endpoints cannot exclude changes during a sample.
  No slot was removed because of its timing. On the Linux 7975WX, entire
  runs with compiler activity at slot boundaries or more than 20% busy
  time on the sibling thread in a slot were repeated.

| Tests | CPU and affinity | Release build |
|---|---|---|
| 01, 12–13 | Xeon W-2275, CPU 2 | GCC 15.2, LLVM 21.1.8 |
| 02 | Cortex-X925, CPU 5, MIDR `0x410fd851` | GCC 13.3, LLVM 18.1.3, native targeting off |
| 03–05, 14–15 | EPYC 9575F, CPU 2 on each of two machines | GCC 13.3, LLVM 18, `-march=znver4` |
| 06 | Threadripper PRO 7975WX, Linux CPU 6 | GCC 13.3, LLVM 18 |
| 07–10 | Threadripper PRO 7975WX, Windows group 0 CPU 10 | MSVC 19.52.37029, high QoS |
| 11 | Core i9-11950H, CPU 6 | GCC 13.3, LLVM 18 |
| 16 | Xeon 6980P, CPU 2 on each of two machines | GCC 13.3, LLVM 18, `-march=graniterapids` |
| 17 | EPYC 9754, CPUs 2 and 3 on one machine | GCC 13.3, LLVM 18, `-march=znver4` |

## How to read the controls

`placement` repeats the matched comparison at the second placement.
The suffix `-alt` denotes a control at the second placement. For the EPYC
and Xeon 6980P builds the listed target applies to **both C and C++**.
For 06 and 11–13, only library targets use `-march=native`. The driver's
text section was identical across all four combinations of P/N and native
targeting on/off. Generic builds omit the processor target.

### Source, build options and library swaps

- `portable` compares P to N with native targeting off for both.
  `as-built` compares generic P to native N. `complete` and `replay`
  repeat the matched and mixed builds respectively on the W-2275 with
  the original full LLVM width order, selecting the same 24 cases.
- `target` uses N throughout and compares generic to targeted builds.
  On EPYC and Xeon 6980P, `driver` changes only the driver's target,
  holding the targeted libraries fixed. `libraries` changes both libraries
  with the targeted driver fixed.
- `online` and `plugin` change only the target of the Online library
  or the LLVM plugin, respectively. On 06 and 11–13 the other library
  stays generic and the loaded objects were checked in the process maps.
  On 16 and 17 the other library stays targeted.
- `interface-native` and `interface-portable` relink the N Online library
  using generic then native `PerfectHashTableJitInterface.c` objects. The
  rest of the library and the plugin stay native or generic respectively.
  `SLP` (superword-level parallelism) compares a native build with `-fno-tree-slp-vectorize` for just
  that file to the normal native build. Relinking can change the layout
  of other functions too. This experiment cannot isolate one instruction.

### Driver and placement controls

- In 03, 14 and 15, `archived` runs the original generic P and targeted N
  executables and libraries on the original CPU. It uses the full online
  order, first RawDog and then LLVM, retaining only the specified cells.
  `archive-driver` compares the two archived drivers using the generic P
  libraries throughout. `archive-libraries` compares archived generic P
  to targeted N libraries with the N driver throughout. `archive-matched`
  compares rebuilt targeted P to archived targeted N libraries using that
  same N driver. These three contrasts preserve the full online order.

- Test 01 `driver` uses the archived D driver and full D case list versus
  the N driver and full N case list, retaining only the 36 common cases.
- For 02, H is the historical driver with D. `driver` compares H to the
  fixed driver with D, `combined` compares H to N and `full` compares D to
  N using the fixed driver. All retain four LLVM widths in four groups of
  six cases. Each of the six permutations of H, D, N is followed by its
  mirror. For each contrast the third arm is omitted and the remaining
  slots are renumbered. They can have an intervening process.
- For 07–10, `reverse` starts with the opposite order and `blind` gives
  both labels the same N executable. Each has its own six blocks.
- For 03 and 05, `same-caller` holds the entire executable identical for
  D and N with revision-specific setup and metadata helpers. The remaining
  layout controls use **only N** on the second placement. B is the normal
  N build. A is the relinked variant. A positive change means the variant
  was faster. `caller-got` changes the setup call to use the global offset
  table, restoring the D loop and call target addresses. `caller-pad` moves
  the N loop by 32 bytes. `pad-raw` adds 16 bytes before the RawDog object,
  `pad-online` adds 16 bytes before the OnlineJit object, shifting both,
  and `pad-both` additionally inserts 48 bytes before RawDog to restore
  its alignment modulo 64. These controls measure sensitivity to placement.
- The three worker comparisons for 03 and 05 use one executable throughout.
  `worker-before` compares D to [d781d8fa](https://github.com/tpn/perfecthash/commit/d781d8fa41b3052ac2e86b70bba61676c7c3af60).
  `worker-change` compares that parent to [7c8e2139](https://github.com/tpn/perfecthash/commit/7c8e213994859d743aec52621221e29ea2a8186c),
  which deferred Unix worker startup for single-worker solves.
  `worker-after` compares that commit to N. These are separate paired
  comparisons. Their percentages need not compose into the D-to-N median.
