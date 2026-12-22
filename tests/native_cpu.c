/*++

Copyright (c) 2026 Trent Nelson
SPDX-License-Identifier: Apache-2.0

Module Name:

    native_cpu.c

Abstract:

    Exercise native CPU recording with synthetic timing fields.

--*/

#ifdef _WIN32
#include <windows.h>

static PROCESSOR_NUMBER TestCpu;
static PROCESSOR_NUMBER NextCpu;

static
VOID
ReadTestProcessor(
    _Out_ PPROCESSOR_NUMBER Cpu
    )
{
    if (TestCpu.Group) {
        *Cpu = TestCpu;
    } else {
        GetCurrentProcessorNumberEx(Cpu);
    }
}

#define GetCurrentProcessorNumberEx ReadTestProcessor
#include "../harness/windows_cpu.h"
#undef GetCurrentProcessorNumberEx

static
LONG
NTAPI
QueryTestPower(
    _In_ POWER_INFORMATION_LEVEL Level,
    _In_opt_ PVOID Input,
    _In_ ULONG InputSize,
    _Out_writes_bytes_(OutputSize) PVOID Output,
    _In_ ULONG OutputSize
    )
{
    PBENCH_POWER_INFO Rows = (PBENCH_POWER_INFO)Output;
    ULONG Index;

    if (Level != ProcessorInformationEx || InputSize != sizeof(WORD) ||
        !Input || *(PWORD)Input != 1 || OutputSize != sizeof(PowerInfo)) {
        return -1;
    }
    for (Index = 0; Index < ARRAYSIZE(PowerInfo); Index++) {
        Rows[Index].Number = Index;
        Rows[Index].CurrentMhz = 1000 + Index;
        Rows[Index].MaxMhz = 2000 + Index;
    }
    TestCpu = NextCpu;
    return 0;
}

#else
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "../harness/linux_cpu.h"
#endif

int
main(
    int ArgumentCount,
    char **Arguments
    )
{
    CPU_SAMPLE Samples[2] = {0};

#ifdef _WIN32
    if (ArgumentCount > 1) {
        TestCpu.Group = 1;
        TestCpu.Number = 3;
        NextCpu = TestCpu;
        QueryGroupPower = QueryTestPower;
        if (!strcmp(Arguments[1], "pinned")) {
            TargetCpu.Group = TestCpu.Group;
            TargetCpu.Mask = (KAFFINITY)1 << TestCpu.Number;
        }
    } else {
        ConfigureWindowsCpu();
    }
#else
    (void)ArgumentCount;
    (void)Arguments;
#endif

    ReadBenchCpu(&Samples[0].Before, 1);
    ReadBenchCpu(&Samples[0].After, 0);
    Samples[1] = Samples[0];
#ifdef _WIN32
    if (TestCpu.Group) {
        // Migrate between CPUs, then between groups at the same CPU index.
        NextCpu.Number++;
        ReadBenchCpu(&Samples[1].Before, 1);
        NextCpu.Group++;
        ReadBenchCpu(&Samples[1].After, 0);
    } else {
        Samples[1].Before.Mhz = Samples[1].After.Mhz = 0;
        Samples[1].Before.MaxMhz = Samples[1].After.MaxMhz = 0;
    }
#else
    Samples[1].Before.Khz = Samples[1].After.Khz = 0;
#endif
    printf("{\"status\":\"ok\",\"samples_ns\":[1,1]");
    PrintBenchCpu(Samples, 2);
    puts("}");
    return 0;
}
