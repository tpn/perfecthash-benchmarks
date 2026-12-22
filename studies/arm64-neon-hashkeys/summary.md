# Paired measurements on DGX Spark GB10

The first table uses all 48 cases for AB. AA and BB each use the six control cases.
Faster counts cases where B had the lower median. MHz changes count timed sides
whose two frequency readings differed. All sides contribute to the timings.

| Processor | CPU | All 48 | Classic 16 | Faster | AA | BB | AB MHz range | AB MHz changes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A725 | 0 | 1.243× | 1.546× | 45/48 | 0.994× | 1.000× | 2808 | 0/864 |
| A725 | 10 | 1.243× | 1.545× | 45/48 | 1.000× | 1.000× | 2808 | 0/864 |
| X925 | 5 | 1.367× | 1.676× | 48/48 | 1.000× | 1.001× | 3900 | 0/864 |
| X925 | 15 | 1.368× | 1.676× | 48/48 | 1.000× | 1.000× | 3900 | 0/864 |

## ClassicPow2 on 31,016 uniform keys

Timings are medians in ns/key. Throughput is the reciprocal of the B median.

| Processor | CPU | c24 A → B | B Gkeys/s | A/B | c25 A → B | B Gkeys/s | A/B |
|---|---:|---:|---:|---:|---:|---:|---:|
| A725 | 0 | 0.49444 → 0.31577 | 3.17 | 1.566× | 0.49411 → 0.31613 | 3.16 | 1.563× |
| A725 | 10 | 0.49756 → 0.31647 | 3.16 | 1.572× | 0.49523 → 0.31613 | 3.16 | 1.567× |
| X925 | 5 | 0.16705 → 0.09258 | 10.80 | 1.804× | 0.16714 → 0.09255 | 10.80 | 1.806× |
| X925 | 15 | 0.16662 → 0.09225 | 10.84 | 1.806× | 0.16668 → 0.09246 | 10.82 | 1.803× |

## MultiplyShiftRX with BipartiteFastRange

Each cell gives the A/B ratio. Values below 1 indicate a slowdown.

| Processor | CPU | c07 | c19 | c31 | c43 |
|---|---:|---:|---:|---:|---:|
| A725 | 0 | 0.9261× | 0.9263× | 1.0660× | 0.9166× |
| A725 | 10 | 0.9307× | 0.9179× | 1.0582× | 0.9486× |
| X925 | 5 | 1.2230× | 1.2199× | 1.1525× | 1.2257× |
| X925 | 15 | 1.2199× | 1.2216× | 1.1534× | 1.2273× |

SHA-256 of [samples.csv](samples.csv) with LF endings is `0a93cee3c57dd286a88e9d771b590ab78e6479e00d4a70b53a9c25616c305498`.
