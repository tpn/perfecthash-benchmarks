/*++

Copyright (c) 2026 Trent Nelson
SPDX-License-Identifier: Apache-2.0

Module Name:

    linux_cpu.h

Abstract:

    Sample Linux logical CPU and cpufreq outside the benchmark timer.
    A zero kHz value indicates that the kernel supplied no frequency.

--*/

#pragma once

// Reserve a distinct exit code for CPU measurement errors.
#define BENCH_CPU_ERROR 78

#include <fcntl.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

typedef struct _CPU_READING {
    int Cpu;
    unsigned long Khz;
} CPU_READING;

typedef struct _CPU_SAMPLE {
    CPU_READING Before;
    CPU_READING After;
} CPU_SAMPLE;

static
void
ReadBenchCpu(
    CPU_READING *Reading,
    int BeforeTiming
    )
{
    static int LastCpu = -1;
    static int File = -1;
    char Path[128];
    char Value[32];
    ssize_t Length;
    int After;

    Reading->Cpu = sched_getcpu();
    Reading->Khz = 0;
    if (Reading->Cpu < 0) {
        perror("sched_getcpu");
        exit(BENCH_CPU_ERROR);
    }

    //
    // Keep the descriptor open across samples on a pinned thread.
    // Guests and some frequency drivers do not expose this file.
    //

    if (Reading->Cpu != LastCpu) {
        if (File >= 0) {
            close(File);
        }
        LastCpu = Reading->Cpu;
        snprintf(Path, sizeof(Path),
                 "/sys/devices/system/cpu/cpu%d/cpufreq/scaling_cur_freq",
                 LastCpu);
        File = open(Path, O_RDONLY | O_CLOEXEC);
    }
    Length = File >= 0 ? pread(File, Value, sizeof(Value) - 1, 0) : -1;
    After = sched_getcpu();
    if (After < 0) {
        perror("sched_getcpu");
        exit(BENCH_CPU_ERROR);
    }
    if (Length > 0 && After == Reading->Cpu) {
        Value[Length] = '\0';
        Reading->Khz = strtoul(Value, NULL, 10);
    }
    if (BeforeTiming) {
        Reading->Cpu = After;
    }
}

static
void
PrintBenchCpu(
    const CPU_SAMPLE *Samples,
    unsigned Count
    )
{
    unsigned Index;
    const CPU_SAMPLE *Sample;

    printf(",\"linux_samples\":[");
    for (Index = 0; Index < Count; Index++) {
        Sample = &Samples[Index];
        printf("%s[%d,%lu,%d,%lu]", Index ? "," : "",
               Sample->Before.Cpu, Sample->Before.Khz,
               Sample->After.Cpu, Sample->After.Khz);
    }
    printf("]");
}
