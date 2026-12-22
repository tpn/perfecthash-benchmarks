/*++

Copyright (c) 2026 Trent Nelson
SPDX-License-Identifier: Apache-2.0

Module Name:

    windows_cpu.h

Abstract:

    Configure the Windows measurement thread in each native driver.
    Capture placement and reported MHz outside each sample's timers.

--*/

#pragma once

// Reserve a distinct exit code for CPU measurement errors.
#define BENCH_CPU_ERROR 78

#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <powrprof.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#pragma comment(lib, "powrprof.lib")

//
// ProcessorInformation returns PROCESSOR_POWER_INFORMATION records.
// Some Windows SDKs omit the declaration.
//

typedef struct _BENCH_POWER_INFO {
    ULONG Number;
    ULONG MaxMhz;
    ULONG CurrentMhz;
    ULONG MhzLimit;
    ULONG MaxIdleState;
    ULONG CurrentIdleState;
} BENCH_POWER_INFO, *PBENCH_POWER_INFO;

typedef struct _CPU_READING {
    PROCESSOR_NUMBER Cpu;
    ULONG Mhz;
    ULONG MaxMhz;
} CPU_READING, *PCPU_READING;

typedef struct _CPU_SAMPLE {
    CPU_READING Before;
    CPU_READING After;
} CPU_SAMPLE, *PCPU_SAMPLE;

typedef LONG (NTAPI *PBENCH_NT_POWER_INFORMATION)(
    _In_ POWER_INFORMATION_LEVEL Level,
    _In_opt_ PVOID Input,
    _In_ ULONG InputSize,
    _Out_writes_bytes_(OutputSize) PVOID Output,
    _In_ ULONG OutputSize
    );

static PBENCH_NT_POWER_INFORMATION QueryGroupPower;
static WORD GroupCount;
static GROUP_AFFINITY TargetCpu;
static BOOLEAN HighQos;
static BENCH_POWER_INFO PowerInfo[64];

static
VOID
ConfigureWindowsCpu(
    VOID
    )
{
    CHAR Pin[32];
    CHAR Qos[16];
    PCHAR Start;
    PCHAR End;
    ULONG Group;
    ULONG Number;
    DWORD Length;
    HMODULE Module;
    FARPROC Procedure;
    PROCESS_POWER_THROTTLING_STATE ProcessState = {0};
    THREAD_POWER_THROTTLING_STATE ThreadState = {0};

    //
    // PowrProf rejects ProcessorInformationEx on some Windows versions.
    // Resolve the group-aware native query only where needed. If it is
    // unavailable, report missing clocks instead of guessing the group.
    //

    GroupCount = GetActiveProcessorGroupCount();
    if (GroupCount > 1) {
        Module = GetModuleHandleW(L"ntdll.dll");
        if (Module) {
            Procedure = GetProcAddress(Module, "NtPowerInformation");
            memcpy(&QueryGroupPower, &Procedure, sizeof(QueryGroupPower));
        }
    }

    Length = GetEnvironmentVariableA("PH_BENCH_WINDOWS_CPU", Pin, sizeof(Pin));
    if (Length) {
        if (Length >= sizeof(Pin)) {
            fprintf(stderr, "Invalid Windows CPU selection\n");
            exit(BENCH_CPU_ERROR);
        }
        Group = strtoul(Pin, &End, 10);
        if (End == Pin || *End != ':' || Group >= GroupCount) {
            fprintf(stderr, "Invalid Windows processor group\n");
            exit(BENCH_CPU_ERROR);
        }
        Start = End + 1;
        Number = strtoul(Start, &End, 10);
        if (End == Start || *End || Number >= sizeof(KAFFINITY) * 8 ||
            Number >= GetActiveProcessorCount((WORD)Group)) {
            fprintf(stderr, "Invalid Windows logical processor\n");
            exit(BENCH_CPU_ERROR);
        }
        TargetCpu.Group = (WORD)Group;
        TargetCpu.Mask = (KAFFINITY)1 << Number;
        if (!SetThreadGroupAffinity(GetCurrentThread(), &TargetCpu, NULL)) {
            fprintf(stderr, "SetThreadGroupAffinity failed (%lu)\n",
                    GetLastError());
            exit(BENCH_CPU_ERROR);
        }
    }

    Length = GetEnvironmentVariableA("PH_BENCH_WINDOWS_QOS", Qos, sizeof(Qos));
    if (!Length || (Length < sizeof(Qos) && !strcmp(Qos, "default"))) {
        return;
    }
    if (Length >= sizeof(Qos) || strcmp(Qos, "high")) {
        fprintf(stderr, "Invalid Windows QoS policy\n");
        exit(BENCH_CPU_ERROR);
    }

    //
    // Opt this child and its measurement thread out of execution-speed
    // throttling. Windows still controls frequency and thermal limits.
    //

    ProcessState.Version = PROCESS_POWER_THROTTLING_CURRENT_VERSION;
    ProcessState.ControlMask = PROCESS_POWER_THROTTLING_EXECUTION_SPEED;
    ThreadState.Version = THREAD_POWER_THROTTLING_CURRENT_VERSION;
    ThreadState.ControlMask = THREAD_POWER_THROTTLING_EXECUTION_SPEED;
    if (!SetProcessInformation(GetCurrentProcess(),
                               ProcessPowerThrottling,
                               &ProcessState,
                               sizeof(ProcessState)) ||
        !SetThreadInformation(GetCurrentThread(),
                              ThreadPowerThrottling,
                              &ThreadState,
                              sizeof(ThreadState))) {
        fprintf(stderr, "Windows HighQoS request failed (%lu)\n",
                GetLastError());
        exit(BENCH_CPU_ERROR);
    }
    HighQos = TRUE;
}

static
VOID
ReadBenchCpu(
    _Out_ PCPU_READING Reading,
    _In_ BOOLEAN BeforeTiming
    )
{
    PPROCESSOR_NUMBER Cpu;
    PROCESSOR_NUMBER After;
    PBENCH_POWER_INFO Power;
    LONG Status;

    Cpu = &Reading->Cpu;
    GetCurrentProcessorNumberEx(Cpu);
    if (TargetCpu.Mask &&
        (Cpu->Group != TargetCpu.Group ||
         Cpu->Number >= sizeof(KAFFINITY) * 8 ||
         TargetCpu.Mask != ((KAFFINITY)1 << Cpu->Number))) {
        fprintf(stderr, "Unexpected Windows processor %u:%u\n",
                (unsigned)Cpu->Group, (unsigned)Cpu->Number);
        exit(BENCH_CPU_ERROR);
    }

    //
    // Request records for the observed group. Never use the unqualified
    // query for a different group or infer CPU indices across groups.
    //

    Reading->Mhz = Reading->MaxMhz = 0;
    if (Cpu->Number >= ARRAYSIZE(PowerInfo)) {
        return;
    }
    Power = &PowerInfo[Cpu->Number];
    Power->CurrentMhz = 0;
    if (QueryGroupPower) {
        Status = QueryGroupPower(ProcessorInformationEx,
                                 &Cpu->Group,
                                 sizeof(Cpu->Group),
                                 PowerInfo,
                                 sizeof(PowerInfo));
    } else if (GroupCount == 1 && Cpu->Group == 0) {
        Status = CallNtPowerInformation(ProcessorInformation,
                                        NULL,
                                        0,
                                        PowerInfo,
                                        sizeof(PowerInfo));
    } else {
        return;
    }

    //
    // A migration during the query makes the clock attribution ambiguous.
    // Leave both MHz fields unknown even when the old CPU has a valid row.
    //

    GetCurrentProcessorNumberEx(&After);
    if (After.Group != Cpu->Group || After.Number != Cpu->Number) {
        if (TargetCpu.Mask) {
            fprintf(stderr, "Pinned Windows CPU changed during power query\n");
            exit(BENCH_CPU_ERROR);
        }
        if (BeforeTiming) {
            *Cpu = After;
        }
        return;
    }
    if (!Status && Power->Number == Cpu->Number && Power->CurrentMhz) {
        Reading->Mhz = Power->CurrentMhz;
        Reading->MaxMhz = Power->MaxMhz;
    }
}

static
VOID
PrintBenchCpu(
    _In_reads_(Count) const CPU_SAMPLE *Samples,
    _In_ unsigned Count
    )
{
    unsigned Index;
    const CPU_READING *Before;
    const CPU_READING *After;

    printf(",\"windows_qos\":\"%s\",\"windows_samples\":[",
           HighQos ? "high" : "default");
    for (Index = 0; Index < Count; Index++) {
        Before = &Samples[Index].Before;
        After = &Samples[Index].After;
        printf("%s[%u,%u,%lu,%lu,%u,%u,%lu,%lu]", Index ? "," : "",
               (unsigned)Before->Cpu.Group, (unsigned)Before->Cpu.Number,
               Before->Mhz, Before->MaxMhz,
               (unsigned)After->Cpu.Group, (unsigned)After->Cpu.Number,
               After->Mhz, After->MaxMhz);
    }
    printf("]");
}
