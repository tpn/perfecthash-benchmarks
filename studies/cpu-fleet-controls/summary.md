# Paired CPU lookup results

Positive percentages mean higher latency. See the [method](README.md) for the reference builds, order and controls. The screen reference identifies the original alert. The additional controls each have their own A and B definitions.

## Matched comparisons

| Test | CPU | Screen reference | Tier | Experiment | Cases | Archived passes | Paired | AB | BA | AA | BB | Typical repeat change, absolute | Blocks above 4% | Cases above 4% in both orders |
|---|---|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 01 | intel-xeon-w-2275-linux | ca03b8cc | AOT_CPP_Portable_Scalar | matched | 36 | +6.29% / +4.62% | -0.18% | -0.43% | -0.30% | -0.41% | +0.41% | 3.18% | 0/6 | 1/36 |
| 02 | arm-cortex-x925-gb10-linux | ca03b8cc | LLVM_MCJIT_Scalar | matched | 24 | +4.51% / +4.51% | +0.07% | +0.06% | +0.33% | -0.09% | -0.10% | 0.41% | 0/6 | 0/24 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | matched | 36 | +6.60% / +4.05% | +1.43% | +0.53% | +1.60% | -0.19% | +0.11% | 1.29% | 0/6 | 4/36 |
| 04 | amd-epyc-9575f-linux | ca03b8cc | LLVM_MCJIT_Scalar | matched | 24 | +7.44% / +7.52% | -0.19% | -0.10% | -0.23% | +0.00% | -0.05% | 0.22% | 0/6 | 0/24 |
| 05 | amd-epyc-9575f-linux | ca03b8cc | RawDog_Scalar_API | matched | 36 | +26.42% / +22.60% | +16.58% | +15.96% | +19.15% | -0.01% | +2.73% | 5.51% | 6/6 | 35/36 |
| 06 | amd-threadripper-pro-7975wx-linux | 6324224d | LLVM_MCJIT_Batch x8 | matched | 24 | +4.32% / +5.00% | +0.32% | +0.05% | +0.38% | +0.11% | -0.38% | 1.00% | 0/6 | 0/24 |
| 07 | amd-threadripper-pro-7975wx-windows | 6324224d | CompactPilot_RawDog AVX-512 x16 | matched | 5 | +5.36% / +5.37% | -0.70% | -0.65% | -1.91% | +1.77% | +0.31% | 2.76% | 0/6 | 0/5 |
| 08 | amd-threadripper-pro-7975wx-windows | 6324224d | CompactPilot_RawDog AVX2 x16 | matched | 5 | +4.27% / +7.17% | -0.50% | -0.48% | -2.09% | +1.86% | -0.10% | 3.36% | 0/6 | 0/5 |
| 09 | amd-threadripper-pro-7975wx-windows | 6324224d | AOT_CPP_Portable_Batch | matched | 40 | +7.09% / +6.76% | +1.00% | +1.95% | +0.18% | +0.35% | +0.06% | 2.80% | 2/6 | 1/40 |
| 10 | amd-threadripper-pro-7975wx-windows | 6324224d | AOT_CPP_Portable_Scalar | matched | 40 | +8.34% / +4.03% | +0.90% | +1.44% | +0.64% | +0.53% | +0.82% | 4.46% | 1/6 | 0/40 |
| 11 | intel-core-i9-11950h-linux | 6324224d | LLVM_MCJIT_Batch x8 | matched | 24 | +7.47% / +4.59% | +0.21% | +1.04% | -0.78% | -0.37% | -0.66% | 2.61% | 0/6 | 0/24 |
| 12 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x8 | matched | 24 | +7.55% / +7.07% | +0.09% | +0.26% | -0.08% | +0.26% | +0.13% | 1.34% | 0/6 | 0/24 |
| 13 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x16 | matched | 24 | +5.87% / +5.28% | -0.17% | -0.28% | +0.06% | +1.12% | +0.03% | 2.05% | 0/6 | 0/24 |
| 14 | amd-epyc-9575f-linux | 6324224d | LLVM_MCJIT_Scalar | matched | 24 | +7.42% / +7.41% | +0.01% | -0.02% | +0.04% | +0.03% | -0.00% | 0.19% | 0/6 | 0/24 |
| 15 | amd-epyc-9575f-linux | 6324224d | RawDog_Scalar_API | matched | 40 | +5.54% / +5.25% | -0.00% | +0.02% | -0.01% | -0.00% | +0.01% | 0.07% | 0/6 | 0/40 |
| 16 | intel-xeon-6980p-linux | 6324224d | LLVM_MCJIT_Batch x8 | matched | 24 | +6.63% / +6.85% | +0.03% | -0.02% | +0.05% | +0.14% | -0.09% | 0.85% | 0/6 | 0/24 |
| 17 | amd-epyc-9754-linux | 6324224d | LLVM_MCJIT_Batch x8 | matched | 24 | +4.68% / +4.22% | -0.10% | -0.07% | -0.18% | -0.01% | -0.25% | 0.39% | 0/6 | 0/24 |

## Additional controls

| Test | CPU | Screen reference | Tier | Experiment | Cases | Archived passes | Paired | AB | BA | AA | BB | Typical repeat change, absolute | Blocks above 4% | Cases above 4% in both orders |
|---|---|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 01 | intel-xeon-w-2275-linux | ca03b8cc | AOT_CPP_Portable_Scalar | driver | 36 | — | +0.32% | +0.29% | +0.80% | +0.19% | +0.25% | 2.41% | 0/6 | 0/36 |
| 02 | arm-cortex-x925-gb10-linux | ca03b8cc | LLVM_MCJIT_Scalar | combined | 24 | — | +5.05% | +4.84% | +5.19% | -0.19% | +0.05% | 0.32% | 6/6 | 18/24 |
| 02 | arm-cortex-x925-gb10-linux | ca03b8cc | LLVM_MCJIT_Scalar | driver | 24 | — | +3.91% | +3.88% | +3.89% | -0.19% | +0.20% | 0.33% | 2/6 | 6/24 |
| 02 | arm-cortex-x925-gb10-linux | ca03b8cc | LLVM_MCJIT_Scalar | full | 24 | — | +1.04% | +0.85% | +1.18% | +0.20% | +0.05% | 0.38% | 0/6 | 0/24 |
| 02 | arm-cortex-x925-gb10-linux | ca03b8cc | LLVM_MCJIT_Scalar | pre-fix | 24 | — | -0.03% | +0.08% | -0.12% | +0.18% | +0.03% | 0.42% | 0/6 | 0/24 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | archive-driver | 36 | — | +1.57% | +1.50% | +1.50% | +0.01% | -0.03% | 0.32% | 0/6 | 3/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | archive-libraries | 36 | — | -4.02% | -5.36% | -4.39% | -0.01% | -0.03% | 0.68% | 0/6 | 0/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | archive-matched | 36 | — | +0.00% | +0.08% | +0.04% | -0.06% | -0.05% | 1.07% | 0/6 | 0/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | archived | 36 | — | -0.25% | -0.12% | -0.45% | -0.00% | -0.01% | 0.38% | 0/6 | 0/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | caller-got | 36 | — | +0.07% | +0.02% | +0.06% | +0.02% | -0.00% | 0.55% | 0/6 | 0/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | caller-pad | 36 | — | -0.02% | +0.00% | -0.03% | +0.07% | +0.01% | 0.25% | 0/6 | 0/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | driver | 36 | — | +0.83% | +0.81% | +0.76% | -0.01% | -0.02% | 0.35% | 1/6 | 0/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | libraries | 36 | — | -8.57% | -8.56% | -8.61% | -0.03% | -0.12% | 0.28% | 0/6 | 0/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | pad-both | 36 | — | +0.02% | +0.01% | +0.04% | -0.12% | -0.05% | 0.69% | 0/6 | 0/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | pad-online | 36 | — | -0.02% | -0.01% | +0.01% | +0.00% | +0.02% | 0.21% | 0/6 | 0/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | pad-raw | 36 | — | +0.02% | +0.03% | +0.05% | +0.06% | -0.16% | 0.42% | 0/6 | 0/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | placement | 36 | — | +1.50% | +1.41% | +1.50% | +0.01% | -0.79% | 1.26% | 1/6 | 6/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | pre-fix | 36 | — | -0.00% | +0.03% | -0.01% | +0.07% | -0.01% | 0.24% | 0/6 | 0/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | pre-fix-alt | 36 | — | -0.08% | -0.20% | -0.05% | +0.07% | +0.01% | 0.29% | 0/6 | 0/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | same-caller | 36 | — | +0.72% | +0.41% | +1.18% | +0.02% | -0.00% | 0.29% | 0/6 | 5/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | target | 36 | — | -8.54% | -8.53% | -8.58% | +0.08% | +0.08% | 0.37% | 0/6 | 0/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | worker-after | 36 | — | -0.01% | -0.09% | -0.04% | +0.04% | -0.02% | 0.19% | 0/6 | 1/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | worker-before | 36 | — | +0.17% | +0.52% | +0.08% | +0.10% | +0.30% | 1.48% | 0/6 | 4/36 |
| 03 | amd-epyc-9575f-linux | ca03b8cc | C_Portable_Scalar | worker-change | 36 | — | +0.30% | +0.06% | +0.58% | -0.12% | +0.05% | 0.53% | 0/6 | 3/36 |
| 04 | amd-epyc-9575f-linux | ca03b8cc | LLVM_MCJIT_Scalar | placement | 24 | — | -0.20% | -0.20% | -0.25% | +0.03% | +0.02% | 0.19% | 0/6 | 0/24 |
| 05 | amd-epyc-9575f-linux | ca03b8cc | RawDog_Scalar_API | caller-got | 36 | — | +0.03% | +0.03% | +0.03% | +0.02% | +0.01% | 0.09% | 0/6 | 0/36 |
| 05 | amd-epyc-9575f-linux | ca03b8cc | RawDog_Scalar_API | caller-pad | 36 | — | -0.03% | -0.04% | -0.02% | +0.04% | +0.00% | 0.14% | 0/6 | 0/36 |
| 05 | amd-epyc-9575f-linux | ca03b8cc | RawDog_Scalar_API | pad-both | 36 | — | +0.02% | +0.01% | +0.06% | -0.01% | -0.03% | 0.11% | 0/6 | 0/36 |
| 05 | amd-epyc-9575f-linux | ca03b8cc | RawDog_Scalar_API | pad-online | 36 | — | -0.00% | -0.02% | +0.02% | +0.01% | +0.01% | 0.09% | 0/6 | 0/36 |
| 05 | amd-epyc-9575f-linux | ca03b8cc | RawDog_Scalar_API | pad-raw | 36 | — | +0.00% | -0.00% | -0.00% | -0.02% | +0.00% | 0.09% | 0/6 | 0/36 |
| 05 | amd-epyc-9575f-linux | ca03b8cc | RawDog_Scalar_API | placement | 36 | — | +19.45% | +13.33% | +19.75% | +0.51% | -0.12% | 5.16% | 6/6 | 35/36 |
| 05 | amd-epyc-9575f-linux | ca03b8cc | RawDog_Scalar_API | same-caller | 36 | — | +16.52% | +13.41% | +19.70% | +0.17% | +0.02% | 1.97% | 6/6 | 35/36 |
| 05 | amd-epyc-9575f-linux | ca03b8cc | RawDog_Scalar_API | worker-after | 36 | — | -5.25% | -5.21% | -5.26% | -0.00% | +0.00% | 0.12% | 0/6 | 0/36 |
| 05 | amd-epyc-9575f-linux | ca03b8cc | RawDog_Scalar_API | worker-before | 36 | — | +4.96% | +2.39% | +5.33% | +2.49% | -1.95% | 9.50% | 3/6 | 9/36 |
| 05 | amd-epyc-9575f-linux | ca03b8cc | RawDog_Scalar_API | worker-change | 36 | — | +18.90% | +18.62% | +23.37% | -0.01% | +0.04% | 3.93% | 6/6 | 36/36 |
| 06 | amd-threadripper-pro-7975wx-linux | 6324224d | LLVM_MCJIT_Batch x8 | SLP | 24 | — | +2.69% | +2.59% | +2.39% | +0.46% | +0.24% | 1.04% | 0/6 | 1/24 |
| 06 | amd-threadripper-pro-7975wx-linux | 6324224d | LLVM_MCJIT_Batch x8 | as-built | 24 | — | +5.14% | +4.78% | +5.65% | -0.07% | +0.31% | 1.05% | 6/6 | 15/24 |
| 06 | amd-threadripper-pro-7975wx-linux | 6324224d | LLVM_MCJIT_Batch x8 | interface-native | 24 | — | +5.27% | +5.27% | +5.55% | -0.15% | -0.16% | 1.03% | 5/6 | 19/24 |
| 06 | amd-threadripper-pro-7975wx-linux | 6324224d | LLVM_MCJIT_Batch x8 | interface-portable | 24 | — | +4.89% | +4.76% | +5.50% | -0.57% | -0.63% | 1.21% | 4/6 | 13/24 |
| 06 | amd-threadripper-pro-7975wx-linux | 6324224d | LLVM_MCJIT_Batch x8 | online | 24 | — | +5.35% | +5.36% | +5.07% | +0.22% | -0.18% | 1.03% | 6/6 | 17/24 |
| 06 | amd-threadripper-pro-7975wx-linux | 6324224d | LLVM_MCJIT_Batch x8 | plugin | 24 | — | +0.16% | +0.15% | +0.16% | +0.61% | +0.50% | 1.06% | 0/6 | 0/24 |
| 06 | amd-threadripper-pro-7975wx-linux | 6324224d | LLVM_MCJIT_Batch x8 | portable | 24 | — | +0.05% | +0.22% | +0.02% | -0.34% | +0.05% | 0.90% | 0/6 | 0/24 |
| 06 | amd-threadripper-pro-7975wx-linux | 6324224d | LLVM_MCJIT_Batch x8 | target | 24 | — | +5.04% | +5.10% | +4.62% | -0.33% | +0.71% | 1.16% | 5/6 | 15/24 |
| 07 | amd-threadripper-pro-7975wx-windows | 6324224d | CompactPilot_RawDog AVX-512 x16 | blind | 5 | — | +0.12% | +0.22% | -0.18% | -0.60% | +0.15% | 0.92% | 0/6 | 0/5 |
| 07 | amd-threadripper-pro-7975wx-windows | 6324224d | CompactPilot_RawDog AVX-512 x16 | reverse | 5 | — | -0.55% | -0.09% | -0.50% | +0.44% | +0.17% | 0.82% | 0/6 | 0/5 |
| 08 | amd-threadripper-pro-7975wx-windows | 6324224d | CompactPilot_RawDog AVX2 x16 | blind | 5 | — | -0.07% | +0.27% | -0.21% | -0.21% | +0.03% | 0.84% | 0/6 | 0/5 |
| 08 | amd-threadripper-pro-7975wx-windows | 6324224d | CompactPilot_RawDog AVX2 x16 | reverse | 5 | — | -0.36% | -0.07% | -0.34% | +0.08% | +0.37% | 0.81% | 0/6 | 0/5 |
| 09 | amd-threadripper-pro-7975wx-windows | 6324224d | AOT_CPP_Portable_Batch | blind | 40 | — | -0.13% | -0.10% | -0.34% | -0.15% | +0.21% | 1.26% | 0/6 | 0/40 |
| 09 | amd-threadripper-pro-7975wx-windows | 6324224d | AOT_CPP_Portable_Batch | reverse | 40 | — | -0.25% | -0.37% | -0.19% | -0.23% | -0.05% | 2.00% | 0/6 | 0/40 |
| 10 | amd-threadripper-pro-7975wx-windows | 6324224d | AOT_CPP_Portable_Scalar | blind | 40 | — | +0.04% | +0.28% | -0.15% | -0.10% | +0.20% | 1.84% | 0/6 | 0/40 |
| 10 | amd-threadripper-pro-7975wx-windows | 6324224d | AOT_CPP_Portable_Scalar | reverse | 40 | — | -0.15% | +0.29% | -0.43% | -0.14% | -0.39% | 2.25% | 0/6 | 0/40 |
| 11 | intel-core-i9-11950h-linux | 6324224d | LLVM_MCJIT_Batch x8 | SLP | 24 | — | +6.84% | +6.39% | +7.15% | +0.85% | -1.39% | 2.86% | 6/6 | 19/24 |
| 11 | intel-core-i9-11950h-linux | 6324224d | LLVM_MCJIT_Batch x8 | as-built | 24 | — | +8.21% | +8.65% | +6.38% | -0.01% | -0.36% | 4.11% | 6/6 | 19/24 |
| 11 | intel-core-i9-11950h-linux | 6324224d | LLVM_MCJIT_Batch x8 | interface-native | 24 | — | +6.94% | +7.95% | +6.05% | -0.69% | -0.22% | 3.41% | 5/6 | 21/24 |
| 11 | intel-core-i9-11950h-linux | 6324224d | LLVM_MCJIT_Batch x8 | interface-portable | 24 | — | +3.75% | +3.43% | +4.43% | +0.19% | +0.07% | 2.24% | 3/6 | 9/24 |
| 11 | intel-core-i9-11950h-linux | 6324224d | LLVM_MCJIT_Batch x8 | online | 24 | — | +7.76% | +8.72% | +7.72% | -0.24% | +0.04% | 3.92% | 6/6 | 20/24 |
| 11 | intel-core-i9-11950h-linux | 6324224d | LLVM_MCJIT_Batch x8 | plugin | 24 | — | -0.04% | +0.13% | +0.03% | -1.22% | +0.06% | 1.81% | 0/6 | 0/24 |
| 11 | intel-core-i9-11950h-linux | 6324224d | LLVM_MCJIT_Batch x8 | portable | 24 | — | -0.03% | -0.09% | -0.01% | -0.22% | +0.12% | 1.16% | 0/6 | 0/24 |
| 11 | intel-core-i9-11950h-linux | 6324224d | LLVM_MCJIT_Batch x8 | target | 24 | — | +5.40% | +4.15% | +6.12% | +0.07% | -1.71% | 3.12% | 5/6 | 10/24 |
| 12 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x8 | SLP | 24 | — | +3.77% | +3.61% | +4.23% | +0.18% | -0.06% | 1.49% | 3/6 | 8/24 |
| 12 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x8 | as-built | 24 | — | +4.27% | +4.13% | +4.36% | +0.36% | -0.06% | 1.19% | 3/6 | 11/24 |
| 12 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x8 | complete | 24 | — | +0.03% | -0.10% | +0.13% | -0.06% | -0.17% | 1.25% | 0/6 | 0/24 |
| 12 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x8 | interface-native | 24 | — | +3.69% | +3.58% | +3.56% | -0.00% | +0.05% | 0.94% | 2/6 | 7/24 |
| 12 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x8 | interface-portable | 24 | — | +4.85% | +5.02% | +4.66% | +0.25% | -0.23% | 1.05% | 5/6 | 13/24 |
| 12 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x8 | online | 24 | — | +5.01% | +4.79% | +4.68% | +0.30% | +0.32% | 1.53% | 5/6 | 15/24 |
| 12 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x8 | plugin | 24 | — | +0.34% | +0.28% | +0.34% | -0.08% | +0.10% | 1.46% | 0/6 | 0/24 |
| 12 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x8 | portable | 24 | — | +0.02% | +0.09% | +0.00% | -0.01% | +0.03% | 1.06% | 0/6 | 0/24 |
| 12 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x8 | replay | 24 | — | +4.32% | +4.69% | +4.52% | -0.07% | +0.55% | 1.40% | 5/6 | 13/24 |
| 12 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x8 | target | 24 | — | +4.65% | +4.89% | +4.48% | -0.04% | -0.10% | 1.17% | 4/6 | 11/24 |
| 13 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x16 | SLP | 24 | — | -1.56% | -1.77% | -0.94% | -0.31% | +0.00% | 1.51% | 0/6 | 3/24 |
| 13 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x16 | as-built | 24 | — | +1.47% | +1.75% | +0.86% | +0.09% | -0.62% | 1.21% | 0/6 | 1/24 |
| 13 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x16 | complete | 24 | — | -0.14% | +0.17% | -0.35% | +0.15% | -0.28% | 2.12% | 0/6 | 0/24 |
| 13 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x16 | interface-native | 24 | — | +0.54% | +0.84% | +0.14% | -0.11% | +0.14% | 2.01% | 0/6 | 2/24 |
| 13 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x16 | interface-portable | 24 | — | +0.08% | +0.48% | -0.05% | +0.29% | -1.01% | 1.85% | 0/6 | 3/24 |
| 13 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x16 | online | 24 | — | +0.11% | -0.21% | +1.11% | -0.10% | -0.21% | 2.05% | 0/6 | 2/24 |
| 13 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x16 | plugin | 24 | — | -0.27% | -0.33% | -0.27% | +0.27% | +0.04% | 1.20% | 0/6 | 0/24 |
| 13 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x16 | portable | 24 | — | +0.28% | +0.16% | +0.20% | +0.04% | +0.04% | 1.35% | 0/6 | 0/24 |
| 13 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x16 | replay | 24 | — | +0.72% | +0.97% | +0.41% | +0.03% | +0.14% | 1.71% | 0/6 | 2/24 |
| 13 | intel-xeon-w-2275-linux | 6324224d | LLVM_MCJIT_Batch x16 | target | 24 | — | +0.49% | +0.28% | +1.23% | +0.32% | -0.56% | 1.68% | 0/6 | 4/24 |
| 14 | amd-epyc-9575f-linux | 6324224d | LLVM_MCJIT_Scalar | archive-driver | 24 | — | +7.70% | +7.68% | +7.73% | +0.02% | +0.01% | 0.14% | 6/6 | 18/24 |
| 14 | amd-epyc-9575f-linux | 6324224d | LLVM_MCJIT_Scalar | archive-libraries | 24 | — | -0.03% | -0.03% | -0.06% | +0.01% | +0.01% | 0.15% | 0/6 | 0/24 |
| 14 | amd-epyc-9575f-linux | 6324224d | LLVM_MCJIT_Scalar | archive-matched | 24 | — | +0.03% | +0.09% | -0.02% | +0.02% | +0.04% | 0.15% | 0/6 | 0/24 |
| 14 | amd-epyc-9575f-linux | 6324224d | LLVM_MCJIT_Scalar | archived | 24 | — | +7.62% | +7.57% | +7.64% | +0.03% | -0.10% | 0.22% | 6/6 | 18/24 |
| 14 | amd-epyc-9575f-linux | 6324224d | LLVM_MCJIT_Scalar | driver | 24 | — | -0.03% | +0.01% | -0.00% | -0.06% | -0.03% | 0.23% | 0/6 | 0/24 |
| 14 | amd-epyc-9575f-linux | 6324224d | LLVM_MCJIT_Scalar | libraries | 24 | — | -7.08% | -7.11% | -6.98% | -0.04% | -0.12% | 0.18% | 0/6 | 0/24 |
| 14 | amd-epyc-9575f-linux | 6324224d | LLVM_MCJIT_Scalar | placement | 24 | — | +0.01% | +0.04% | -0.02% | +0.03% | +0.05% | 0.17% | 0/6 | 0/24 |
| 14 | amd-epyc-9575f-linux | 6324224d | LLVM_MCJIT_Scalar | target | 24 | — | -7.08% | -7.06% | -7.09% | -0.01% | +0.04% | 0.20% | 0/6 | 0/24 |
| 15 | amd-epyc-9575f-linux | 6324224d | RawDog_Scalar_API | archive-driver | 40 | — | +5.56% | +5.58% | +5.57% | +0.01% | -0.04% | 0.15% | 6/6 | 37/40 |
| 15 | amd-epyc-9575f-linux | 6324224d | RawDog_Scalar_API | archive-libraries | 40 | — | +0.00% | -0.00% | +0.01% | -0.00% | -0.04% | 0.11% | 0/6 | 0/40 |
| 15 | amd-epyc-9575f-linux | 6324224d | RawDog_Scalar_API | archive-matched | 40 | — | +0.02% | +0.02% | +0.03% | -0.06% | -0.01% | 0.26% | 1/6 | 0/40 |
| 15 | amd-epyc-9575f-linux | 6324224d | RawDog_Scalar_API | archived | 40 | — | +5.50% | +5.44% | +5.50% | -0.01% | +0.02% | 0.44% | 3/6 | 28/40 |
| 15 | amd-epyc-9575f-linux | 6324224d | RawDog_Scalar_API | driver | 40 | — | -0.01% | -0.02% | -0.00% | +0.01% | -0.01% | 0.07% | 0/6 | 0/40 |
| 15 | amd-epyc-9575f-linux | 6324224d | RawDog_Scalar_API | libraries | 40 | — | -5.27% | -5.22% | -5.29% | -0.00% | -0.01% | 0.13% | 0/6 | 0/40 |
| 15 | amd-epyc-9575f-linux | 6324224d | RawDog_Scalar_API | placement | 40 | — | -0.02% | +0.00% | -0.07% | +0.00% | +0.00% | 0.11% | 0/6 | 0/40 |
| 15 | amd-epyc-9575f-linux | 6324224d | RawDog_Scalar_API | target | 40 | — | -5.26% | -5.26% | -5.25% | +0.01% | +0.01% | 0.09% | 0/6 | 0/40 |
| 16 | intel-xeon-6980p-linux | 6324224d | LLVM_MCJIT_Batch x8 | driver | 24 | — | -0.09% | +0.00% | -0.11% | +0.20% | +0.15% | 0.74% | 0/6 | 2/24 |
| 16 | intel-xeon-6980p-linux | 6324224d | LLVM_MCJIT_Batch x8 | driver-alt | 24 | — | +0.16% | +0.03% | +0.09% | +0.15% | -0.04% | 0.75% | 0/6 | 0/24 |
| 16 | intel-xeon-6980p-linux | 6324224d | LLVM_MCJIT_Batch x8 | libraries | 24 | — | +5.82% | +6.08% | +6.76% | -0.12% | +0.09% | 0.83% | 6/6 | 19/24 |
| 16 | intel-xeon-6980p-linux | 6324224d | LLVM_MCJIT_Batch x8 | libraries-alt | 24 | — | +7.16% | +6.94% | +7.28% | -0.22% | -0.35% | 0.73% | 6/6 | 20/24 |
| 16 | intel-xeon-6980p-linux | 6324224d | LLVM_MCJIT_Batch x8 | online-alt | 24 | — | +6.14% | +6.68% | +6.13% | -0.06% | +0.01% | 0.93% | 6/6 | 19/24 |
| 16 | intel-xeon-6980p-linux | 6324224d | LLVM_MCJIT_Batch x8 | placement | 24 | — | +0.09% | +0.22% | -0.18% | -0.00% | +0.05% | 0.91% | 0/6 | 0/24 |
| 16 | intel-xeon-6980p-linux | 6324224d | LLVM_MCJIT_Batch x8 | plugin-alt | 24 | — | -0.01% | +0.18% | -0.01% | +0.12% | +0.20% | 0.80% | 0/6 | 0/24 |
| 16 | intel-xeon-6980p-linux | 6324224d | LLVM_MCJIT_Batch x8 | target | 24 | — | +6.88% | +6.58% | +6.21% | -0.01% | -0.09% | 0.70% | 6/6 | 17/24 |
| 16 | intel-xeon-6980p-linux | 6324224d | LLVM_MCJIT_Batch x8 | target-alt | 24 | — | +7.36% | +7.41% | +7.15% | +0.11% | -0.12% | 0.80% | 6/6 | 19/24 |
| 17 | amd-epyc-9754-linux | 6324224d | LLVM_MCJIT_Batch x8 | driver | 24 | — | -0.06% | -0.03% | +0.03% | -0.15% | -0.11% | 0.39% | 0/6 | 0/24 |
| 17 | amd-epyc-9754-linux | 6324224d | LLVM_MCJIT_Batch x8 | driver-alt | 24 | — | +0.09% | +0.09% | +0.05% | +0.03% | +0.06% | 0.37% | 0/6 | 0/24 |
| 17 | amd-epyc-9754-linux | 6324224d | LLVM_MCJIT_Batch x8 | libraries | 24 | — | +4.96% | +5.06% | +4.95% | -0.14% | -0.20% | 0.43% | 6/6 | 18/24 |
| 17 | amd-epyc-9754-linux | 6324224d | LLVM_MCJIT_Batch x8 | libraries-alt | 24 | — | +4.94% | +4.71% | +5.06% | +0.09% | +0.08% | 0.37% | 6/6 | 17/24 |
| 17 | amd-epyc-9754-linux | 6324224d | LLVM_MCJIT_Batch x8 | online-alt | 24 | — | +4.87% | +4.80% | +4.94% | -0.00% | -0.06% | 0.34% | 6/6 | 16/24 |
| 17 | amd-epyc-9754-linux | 6324224d | LLVM_MCJIT_Batch x8 | placement | 24 | — | +0.04% | -0.11% | +0.14% | -0.08% | +0.11% | 0.38% | 0/6 | 0/24 |
| 17 | amd-epyc-9754-linux | 6324224d | LLVM_MCJIT_Batch x8 | plugin-alt | 24 | — | -0.07% | -0.08% | -0.00% | -0.07% | +0.04% | 0.39% | 0/6 | 0/24 |
| 17 | amd-epyc-9754-linux | 6324224d | LLVM_MCJIT_Batch x8 | target | 24 | — | +4.85% | +4.84% | +4.93% | -0.13% | +0.06% | 0.42% | 6/6 | 17/24 |
| 17 | amd-epyc-9754-linux | 6324224d | LLVM_MCJIT_Batch x8 | target-alt | 24 | — | +4.90% | +4.71% | +5.00% | +0.05% | +0.03% | 0.40% | 6/6 | 17/24 |

## EPYC 9575F scalar timing distributions

Each mean gives every timed sample equal weight in ns/key. A slow sample exceeds twice its own nine-sample median. All samples enter the mean.

| Test | Experiment | Samples per arm | Mean A | Mean B | Change | Slow A | Slow B |
|---|---|---:|---:|---:|---:|---:|---:|
| 03 | matched | 3888 | 4.883 | 4.708 | -3.59% | 14 | 0 |
| 03 | placement | 3888 | 4.906 | 4.719 | -3.81% | 19 | 0 |
| 03 | same-caller | 3888 | 4.878 | 4.689 | -3.89% | 12 | 0 |
| 03 | worker-after | 3888 | 4.730 | 4.698 | -0.69% | 0 | 0 |
| 03 | worker-before | 3888 | 4.833 | 4.953 | +2.48% | 13 | 15 |
| 03 | worker-change | 3888 | 4.970 | 4.741 | -4.60% | 19 | 0 |
| 05 | matched | 3888 | 3.452 | 3.578 | +3.64% | 157 | 0 |
| 05 | placement | 3888 | 3.483 | 3.569 | +2.47% | 233 | 0 |
| 05 | same-caller | 3888 | 3.481 | 3.541 | +1.74% | 213 | 0 |
| 05 | worker-after | 3888 | 3.732 | 3.542 | -5.09% | 0 | 0 |
| 05 | worker-before | 3888 | 3.424 | 3.595 | +4.98% | 210 | 213 |
| 05 | worker-change | 3888 | 3.522 | 3.682 | +4.54% | 217 | 0 |

## Worker comparison process totals

Medians across 12 launches per arm. Each slot covers both scalar tiers, setup, verification and teardown. Switch counts cover the child process lifetime.

| Experiment | Arm | Elapsed seconds | Voluntary switches | Involuntary switches |
|---|---|---:|---:|---:|
| worker-after | A | 1.915 | 1 | 90 |
| worker-after | B | 1.853 | 1 | 91 |
| worker-before | A | 3.526 | 93890 | 1331 |
| worker-before | B | 3.548 | 93769.5 | 1332.5 |
| worker-change | A | 3.548 | 94008 | 1334.5 |
| worker-change | B | 1.917 | 1 | 90 |

- `targets.csv` SHA-256 `30958ffc1f12934b989e3f2968bb2cbd4bf8b2ef92b0238aea77fc0d7f8cd57c`
- `samples.csv` SHA-256 `0abc0817935f1ec92099a2de13ff68334539a8c85c28461875572d39b4eb7775`
- `worker_slots.csv` SHA-256 `c80db85e04dcb3260850857a1468274ba630020ed0b6476a309e98eb01635ed1`
