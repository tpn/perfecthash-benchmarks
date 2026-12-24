/*++

Copyright (c) 2026 Trent Nelson
SPDX-License-Identifier: Apache-2.0

Module Name:

    extra.c

Abstract:

    Measure repository HashKeys functions and CompactPilot lookup directly.
    Only the prepare command constructs tables or writes files.

--*/

#if defined(__linux__) && !defined(_GNU_SOURCE)
#define _GNU_SOURCE
#endif

#include "stdafx.h"
#include "PilotMphf.h"
#include "ChmOnline01RawDogEmit.h"
#include <PerfectHash/PerfectHashOnlineJit.h>
#include "PerfectHashOnlineJitPrivate.h"
#include <stdio.h>
#include <string.h>
#include <time.h>
#ifdef _WIN32
#include "../windows_cpu.h"
#elif defined(__linux__)
#include "../linux_cpu.h"
#endif

#define SAMPLES 9
#define CHECK(Test) do {                                               \
    if (!(Test)) {                                                     \
        fprintf(stderr, "extra.c:%d: %s failed\n", __LINE__, #Test);   \
        exit(EXIT_FAILURE);                                            \
    }                                                                  \
} while (0)

typedef struct _FIXTURE {
    const char *Id;
    const char *Name;
    const char *Hash;
    const char *Layout;
    PERFECT_HASH_HASH_FUNCTION_ID HashId;
    uint32_t Count;
    uint32_t Bits;
    uint32_t HashMask;
    uint32_t IndexMask;
    uint32_t Elements;
    uint32_t Seeds[5];
} FIXTURE;

#include <fixtures.h>

typedef struct _RESULT {
    const char *Tier;
    const char *Isa;
    uint32_t Width;
    BOOLEAN Vector;
    uint64_t Cold;
    uint64_t Warm;
    uint64_t Times[SAMPLES];
    unsigned Repetitions;
#if defined(_WIN32) || defined(__linux__)
    CPU_SAMPLE CpuSamples[SAMPLES];
#endif
} RESULT;

static const char *Directory;
static BOOLEAN VerifyOnly;

static
uint64_t
Now(
    VOID
    )
{
#ifdef PH_WINDOWS
    static LARGE_INTEGER Frequency;
    LARGE_INTEGER Counter;
    uint64_t Quotient;
    uint64_t Remainder;

    if (!Frequency.QuadPart) {
        CHECK(QueryPerformanceFrequency(&Frequency));
    }
    CHECK(QueryPerformanceCounter(&Counter));
    Quotient = Counter.QuadPart / Frequency.QuadPart;
    Remainder = Counter.QuadPart % Frequency.QuadPart;
    return Quotient * 1000000000ull +
           Remainder * 1000000000ull / Frequency.QuadPart;
#else
    struct timespec T;

    CHECK(clock_gettime(CLOCK_MONOTONIC, &T) == 0);
    return T.tv_sec * 1000000000ull + T.tv_nsec;
#endif
}

//
// The lookup assignment size can remain 16 bits even when a graph
// needs 32-bit vertex IDs. Match the solver's pair storage independently.
//

static
unsigned
VertexBits(
    _In_ const FIXTURE *F
    )
{
    return F->Bits == 16 && F->Elements <= 65536u ? 16u : 32u;
}

static
void
Print(
    _In_ const FIXTURE *F,
    _In_ const RESULT *R,
    _In_opt_ const char *Problem
    )
{
    unsigned Pass;

    if (VerifyOnly && !Problem) {
        return;
    }
    printf("{\"fixture\":\"%s\",\"hash\":\"%s\",\"n\":%u,\"bits\":%u,"
           "\"graph\":\"%s\",\"tier\":\"%s\",\"isa\":\"%s\",\"width\":%u,"
           "\"is_vector\":%s,\"status\":\"%s\"",
           F->Name, F->Hash, F->Count, F->Bits, F->Layout, R->Tier, R->Isa,
           R->Width, Problem ? "null" : (R->Vector ? "true" : "false"),
           Problem ? "unsupported" : "ok");
    if (!strcmp(R->Tier, "HashKeys")) {
        printf(",\"vertex_bits\":%u", VertexBits(F));
    }
    if (Problem) {
        printf(",\"reason\":\"%s\"", Problem);
    } else {
        if (R->Cold) {
            printf(",\"compile_cold_us\":%.3f,\"compile_warm_us\":%.3f",
                   R->Cold / 1000.0, R->Warm / 1000.0);
        }
        printf(",\"queries\":%u,\"samples_ns\":[", F->Count * R->Repetitions);
        for (Pass = 0; Pass < SAMPLES; Pass++) {
            printf("%s%llu", Pass ? "," : "",
                   (unsigned long long)R->Times[Pass]);
        }
        printf("]");
#if defined(_WIN32) || defined(__linux__)
        PrintBenchCpu(R->CpuSamples, SAMPLES);
#endif
    }
    puts("}");
    fflush(stdout);
}

static
FILE *
Open(
    _In_ const char *Id,
    _In_ const char *Suffix,
    _In_ const char *Mode
    )
{
    char Path[4096];
    int Length;
    FILE *File;

    Length = snprintf(Path, sizeof(Path), "%s/%s.%s", Directory, Id, Suffix);
    CHECK(Length > 0 && (size_t)Length < sizeof(Path));
    File = fopen(Path, Mode);
    if (!File) {
        perror(Path);
        exit(EXIT_FAILURE);
    }
    return File;
}

static
void *
Read(
    _In_ const char *Id,
    _In_ const char *Suffix,
    _In_ size_t Size
    )
{
    FILE *File;
    void *Data;

    File = Open(Id, Suffix, "rb");
    Data = malloc(Size);
    CHECK(Data && fread(Data, Size, 1, File) == 1);
    CHECK(fgetc(File) == EOF && !ferror(File));
    CHECK(fclose(File) == 0);
    return Data;
}

#if defined(PH_RAWDOG_X64) && !defined(PH_MAC)
#define X64_FLEET
#define DECLARE_HASH(Name)                                      \
    extern GRAPH_HASH_KEYS GraphHashKeys##Name##_AVX2;          \
    extern GRAPH_HASH_KEYS GraphHashKeys##Name##_AVX512;        \
    extern GRAPH_HASH_KEYS GraphHashKeys16##Name##_AVX2;        \
    extern GRAPH_HASH_KEYS GraphHashKeys16##Name##_AVX512;

DECLARE_HASH(MultiplyShiftR)
DECLARE_HASH(MultiplyShiftRX)
DECLARE_HASH(Mulshrolate2RX)
DECLARE_HASH(Mulshrolate4RX)
DECLARE_HASH(XorShiftMultiplyRX)
DECLARE_HASH(MultiplyXorShiftMultiplyRX)

static
BOOLEAN
HasAvx(
    _In_ BOOLEAN Wide
    )
{
#if defined(_MSC_VER)
    int Info[4];
    unsigned Mask;

    __cpuid(Info, 1);
    Mask = Wide ? 0xe6u : 6u;
    if (!(Info[2] & (1 << 27)) || (_xgetbv(0) & Mask) != Mask) {
        return FALSE;
    }
    __cpuidex(Info, 7, 0);
    Mask = (1u << 5);
    if (Wide) {
        Mask |= (1u << 16) | (1u << 17) | (1u << 28) |
                (1u << 30) | (1u << 31);
    }
    return ((unsigned)Info[1] & Mask) == Mask;
#else
    return __builtin_cpu_supports("avx2") &&
           (!Wide || (__builtin_cpu_supports("avx512f") &&
                      __builtin_cpu_supports("avx512bw") &&
                      __builtin_cpu_supports("avx512vl") &&
                      __builtin_cpu_supports("avx512cd") &&
                      __builtin_cpu_supports("avx512dq")));
#endif
}

static
PGRAPH_HASH_KEYS
AvxHash(
    _In_ const FIXTURE *F,
    _In_ BOOLEAN Wide
    )
{
#define DISPATCH(Name)                                                \
    case PerfectHashHash##Name##FunctionId:                           \
        if (VertexBits(F) == 16) {                                      \
            return Wide ? GraphHashKeys16##Name##_AVX512               \
                        : GraphHashKeys16##Name##_AVX2;                \
        }                                                             \
        return Wide ? GraphHashKeys##Name##_AVX512                     \
                    : GraphHashKeys##Name##_AVX2;

    switch ((unsigned)F->HashId) {
        DISPATCH(MultiplyShiftR)
        DISPATCH(MultiplyShiftRX)
        DISPATCH(Mulshrolate2RX)
        DISPATCH(Mulshrolate4RX)
        DISPATCH(XorShiftMultiplyRX)
        DISPATCH(MultiplyXorShiftMultiplyRX)
        default:
            return NULL;
    }
}
#endif

//
// Cross-check vertex pairs by following both assigned entries back to the
// independently saved lookup output. No table loads occur during timing.
//

static
void
CheckPairs(
    _In_ const FIXTURE *F,
    _In_ const GRAPH *Graph
    )
{
    uint32_t *Expected;
    void *Assigned;
    unsigned Index;
    unsigned A;
    unsigned B;
    unsigned Slot;

    Expected = Read(F->Id, "expected", F->Count * sizeof(uint32_t));
    Assigned = Read(F->Id, "table", F->Elements * (F->Bits / 8u));
    for (Index = 0; Index < F->Count; Index++) {
        A = VertexBits(F) == 16 ? Graph->Vertex16Pairs[Index].Vertex1 :
                            Graph->VertexPairs[Index].Vertex1;
        B = VertexBits(F) == 16 ? Graph->Vertex16Pairs[Index].Vertex2 :
                            Graph->VertexPairs[Index].Vertex2;
        CHECK(A < F->Elements && B < F->Elements && A != B);
        if (F->Bits == 16) {
            Slot = ((uint16_t *)Assigned)[A] + ((uint16_t *)Assigned)[B];
        } else {
            Slot = ((uint32_t *)Assigned)[A] + ((uint32_t *)Assigned)[B];
        }
        CHECK((Slot & F->IndexMask) == Expected[Index]);
    }
    free(Assigned);
    free(Expected);
}

static
void
RunHash(
    _In_ const FIXTURE *F
    )
{
    static GRAPH Graph;
    static PERFECT_HASH_CONTEXT Context;
    static PERFECT_HASH_TABLE Table;
    RESULT Rows[3] = {{"HashKeys", "Scalar", 1, FALSE}};
    PGRAPH_HASH_KEYS Functions[3];
    PKEY Keys;
    void *Reference;
    void *Output;
    size_t Size;
    unsigned Count;
    unsigned Index;
    unsigned Row;
    unsigned Pass;
    unsigned Repetition;
    uint64_t Start;
    BOOLEAN Fast;

    fprintf(stderr, "HashKeys %s %s %s\n", F->Id, F->Hash, F->Layout);
    Graph.Context = &Context;
    Context.Table = &Table;
    CHECK(QueryPerformanceFrequency(&Context.Frequency));
    Table.HashFunctionId = F->HashId;
    Table.HashMask = F->HashMask;
    Fast = !strcmp(F->Layout, "BipartiteFastRange");
    Table.State.UsingFastRange = Fast;
    Table.State.UsingBipartite = Fast;
    Table.Bank1Elements = Fast ? F->HashMask : F->Elements;
    Graph.Bank1Vertices = Table.Bank1Elements;
    Graph.VertexMask = Table.HashMask;
    Graph.NumberOfVertices = F->Elements;
    Graph.Flags.UsingAssigned16 = (VertexBits(F) == 16);
    Graph.NumberOfSeeds = HashRoutineNumberOfSeeds[F->HashId];
    memcpy(&Graph.FirstSeed, F->Seeds, sizeof(F->Seeds));
    Keys = Read(F->Id, "keys", F->Count * sizeof(*Keys));
    Size = F->Count * VertexBits(F) / 4u;
    Output = malloc(Size);
    Reference = malloc(Size);
    CHECK(Reference && Output);
    Functions[0] = VertexBits(F) == 16 ? GraphHashKeys16 : GraphHashKeys;
    Count = 1;
#ifdef X64_FLEET
    if (HasAvx(FALSE)) {
        Rows[Count] = (RESULT){"HashKeys", "AVX2", 8, TRUE};
        Functions[Count++] = AvxHash(F, FALSE);
    }
    if (HasAvx(TRUE)) {
        Rows[Count] = (RESULT){"HashKeys", "AVX-512", 16, TRUE};
        Functions[Count++] = AvxHash(F, TRUE);
    }
#elif defined(PH_HAS_ARM64_NEON)
    if (GraphHasNeon()) {
        Rows[Count] = (RESULT){"HashKeys", "NEON", 4, TRUE};
        Functions[Count++] = GraphHashKeys_NEON;
    }
#endif
    for (Row = 0; Row < Count; Row++) {
        Rows[Row].Repetitions = (500000u + F->Count - 1u) / F->Count;
        Graph.VertexPairs = Output;
        Graph.Flags.UsedNeonHashFunction = FALSE;
        memset(Output, 0xff, Size);
        CHECK(Functions[Row] && Functions[Row](&Graph, F->Count, Keys) == S_OK);
        if (!Row) {
            CheckPairs(F, &Graph);
            memcpy(Reference, Output, Size);
        } else {
#ifdef PH_HAS_ARM64_NEON
            CHECK(Graph.Flags.UsedNeonHashFunction);
#endif
            CHECK(!memcmp(Reference, Output, Size));
        }
    }
    for (Pass = 0; !VerifyOnly && Pass < SAMPLES; Pass++) {
        for (Index = 0; Index < Count; Index++) {
            Row = (Index + Pass) % Count;
            memset(Output, 0xff, Size);
#if defined(_WIN32) || defined(__linux__)
            ReadBenchCpu(&Rows[Row].CpuSamples[Pass].Before, TRUE);
#endif
            Start = Now();
            for (Repetition = 0; Repetition < Rows[Row].Repetitions;
                 Repetition++) {
                CHECK(Functions[Row](&Graph, F->Count, Keys) == S_OK);
            }
            Rows[Row].Times[Pass] = Now() - Start;
#if defined(_WIN32) || defined(__linux__)
            ReadBenchCpu(&Rows[Row].CpuSamples[Pass].After, FALSE);
#endif
            CHECK(!memcmp(Reference, Output, Size));
        }
    }
    for (Row = 0; Row < Count; Row++) {
        Print(F, &Rows[Row], NULL);
    }
    free(Keys);
    free(Reference);
    free(Output);
}

//
// Pilot fixture format is little-endian and pointer free. Store the two
// larger key arrays once so even the low-power host only performs lookups.
//

static const FIXTURE Pilots[] = {
    {"c00", "HologramWorld-31016", "CompactPilot", "CompactPilot", 0, 31016, 8},
    {"c24", "Uniform32_31016", "CompactPilot", "CompactPilot", 0, 31016, 8},
    {"c36", "Uniform32_100000", "CompactPilot", "CompactPilot", 0, 100000, 8},
    {"p1m", "Uniform32_1000000", "CompactPilot", "CompactPilot", 0, 1000000, 8},
    {"p10m", "Uniform32_10000000", "CompactPilot", "CompactPilot", 0, 10000000, 8}
};

static
int
CompareKeys(
    _In_ const void *Left,
    _In_ const void *Right
    )
{
    uint32_t A;
    uint32_t B;

    A = *(const uint32_t *)Left;
    B = *(const uint32_t *)Right;
    return (A > B) - (A < B);
}

static
void
Prepare(
    _In_ const FIXTURE *F
    )
{
    uint32_t *Keys;
    uint32_t Index;
    uint32_t X;
    uint64_t Header[5];
    FILE *File;
    PPH_PILOT_MPHF_TABLE Pilot;

    if (F->Count >= 1000000u) {
        Keys = malloc(sizeof(*Keys) * F->Count);
        CHECK(Keys);
        for (Index = 0; Index < F->Count; Index++) {
            X = (Index + 1u) ^ 0x9e3779b9u;
            X = (X ^ (X >> 16)) * 0x7feb352du;
            X = (X ^ (X >> 15)) * 0x846ca68bu;
            Keys[Index] = X ^ (X >> 16);
        }
        qsort(Keys, F->Count, sizeof(*Keys), CompareKeys);
        File = Open(F->Id, "keys", "wb");
        CHECK(fwrite(Keys, sizeof(*Keys), F->Count, File) == F->Count);
        CHECK(fclose(File) == 0);
    } else {
        Keys = Read(F->Id, "keys", F->Count * sizeof(*Keys));
    }
    CHECK(PhPilotMphfCreate32(Keys, F->Count, 1, 0x2021050819811025ull,
                              &Pilot) == S_OK);
    Header[0] = Pilot->NumberOfKeys;
    Header[1] = Pilot->GlobalSeed;
    Header[2] = Pilot->NumParts;
    Header[3] = Pilot->BucketsPerPart;
    Header[4] = Pilot->SlotsPerPart;
    File = Open(F->Id, "pilot", "wb");
    CHECK(fwrite(Header, sizeof(Header), 1, File) == 1);
    CHECK(fwrite(Pilot->Pilots, Pilot->TotalBuckets, 1, File) == 1);
    CHECK(fwrite(Pilot->Remap, 4, Pilot->RemapCount, File) == Pilot->RemapCount);
    CHECK(fclose(File) == 0);
    fprintf(stderr, "%s seed=%llx attempts=%llu\n", F->Name,
            (unsigned long long)Pilot->GlobalSeed,
            (unsigned long long)Pilot->Attempts);
    PhPilotMphfDestroy(Pilot);
    free(Keys);
}

static
void
LoadPilot(
    _In_ const FIXTURE *F,
    _Out_ PPH_PILOT_MPHF_TABLE P
    )
{
    FILE *File;
    uint64_t Header[5];

    File = Open(F->Id, "pilot", "rb");
    CHECK(fread(Header, sizeof(Header), 1, File) == 1);
    CHECK(Header[0] == F->Count && Header[2] == PhPilotComputeNumParts(F->Count));
    CHECK(Header[3] && Header[2] * Header[3] <= F->Count);
    CHECK(Header[4] && Header[4] <= F->Count * 2u);
    P->NumberOfKeys = Header[0];
    P->GlobalSeed = Header[1];
    P->KeySizeInBytes = 4;
    P->NumParts = (uint32_t)Header[2];
    P->BucketsPerPart = (uint32_t)Header[3];
    P->SlotsPerPart = (uint32_t)Header[4];
    P->TotalBuckets = Header[2] * Header[3];
    P->TotalSlots = Header[2] * Header[4];
    CHECK(P->TotalSlots > F->Count && P->TotalSlots < F->Count * 2u);
    P->RemapCount = (uint32_t)(P->TotalSlots - F->Count);
    P->Pilots = malloc(P->TotalBuckets);
    P->Remap = malloc(P->RemapCount * 4u);
    CHECK(P->Pilots && P->Remap);
    CHECK(fread(P->Pilots, P->TotalBuckets, 1, File) == 1);
    CHECK(fread(P->Remap, 4, P->RemapCount, File) == P->RemapCount);
    CHECK(fgetc(File) == EOF && !ferror(File));
    CHECK(fclose(File) == 0);
}

typedef struct _PILOT_RUN {
    RESULT Stats;
    RAWDOG_PILOT_CODE Code;
    PH_PILOT_BATCH_FUNCTION Batch;
} PILOT_RUN;

//
// Verify the actual generated code. X64 emits SIMD bucket generation with
// scalar byte loads. SVE2 emits predicated multiplication and gathers.
// The ARM64 NEON path only uses vector registers for staging scalar values.
//

static
BOOLEAN
VerifyIsa(
    _In_ const RAWDOG_PILOT_CODE *Code,
    _In_ PERFECT_HASH_JIT_MAX_ISA_ID Isa
    )
{
    size_t Offset;

#if defined(PH_RAWDOG_X64)
    const BYTE Avx2Load[] = {0xc4, 0xc2, 0x7d, 0x35, 0};
    const BYTE Avx512Load[] = {0x62, 0xd2, 0x7d, 0x48, 0x35, 0};
    const BYTE *Bytes;
    size_t Size;

    if (Isa == PerfectHashJitMaxIsaAvx2) {
        Bytes = Avx2Load;
        Size = sizeof(Avx2Load);
    } else {
        Bytes = Avx512Load;
        Size = sizeof(Avx512Load);
    }
    for (Offset = 0; Offset + Size <= Code->Size; Offset++) {
        if (!memcmp(Code->Address + Offset, Bytes, Size)) {
            return TRUE;
        }
    }
#else
    uint32_t Instruction;
    uint32_t Match;

    Match = Isa == PerfectHashJitMaxIsaSve2 ? 0x04d00220u : 0x4e181e00u;
    for (Offset = 0; Offset + 4 <= Code->Size; Offset += 4) {
        memcpy(&Instruction, Code->Address + Offset, 4);
        if (Instruction == Match) {
            return TRUE;
        }
    }
#endif
    return FALSE;
}

static
unsigned
CompilePilot(
    _In_ const FIXTURE *F,
    _In_ const PH_PILOT_MPHF_TABLE *P,
    _Out_ PILOT_RUN *Run,
    _In_ PERFECT_HASH_JIT_MAX_ISA_ID Isa,
    _In_ const char *Label
    )
{
    uint64_t Start;
    uint64_t Elapsed;
    HRESULT Status;
    BOOLEAN Prefetch;
    unsigned Iteration;

    Run->Stats = (RESULT){"CompactPilot_RawDog", Label, 16,
                          Isa != PerfectHashJitMaxIsaNeon};
    Prefetch = (P->TotalBuckets + 4ull * P->RemapCount >= 256u * 1024u);
    for (Iteration = 0; Iteration < 2; Iteration++) {
        Start = VerifyOnly ? 0 : Now();
        Status = RawDogEmitPilotBatch(P, 16, Isa, Prefetch, &Run->Code);
        Elapsed = VerifyOnly ? 0 : Now() - Start;
        if (Status != S_OK) {
            fprintf(stderr, "%s RawDog emitter returned 0x%08x\n",
                    Label, (unsigned)Status);
            CHECK(Iteration == 0 && Status == PH_E_NOT_IMPLEMENTED);
            Print(F, &Run->Stats, "PH_E_NOT_IMPLEMENTED");
            return 0;
        }
        CHECK(VerifyIsa(&Run->Code, Isa));
        if (!Iteration) {
            Run->Stats.Cold = Elapsed;
            RawDogFreePilotCode(Run->Code.Address, Run->Code.Size);
        } else {
            Run->Stats.Warm = Elapsed;
            Run->Batch = (PH_PILOT_BATCH_FUNCTION)(uintptr_t)Run->Code.Address;
        }
    }
    return 1;
}

static
void
RunPilot(
    _In_ const FIXTURE *F,
    _In_ BOOLEAN LookupOnly
    )
{
    PH_PILOT_MPHF_TABLE P = {0};
    PILOT_RUN Runs[3] = {0};
    uint64_t Scratch[3 * 16];
    uint64_t Start;
    unsigned Count;
    unsigned Row;
    unsigned Index;
    unsigned Pass;
    unsigned Repetition;
    uint32_t *Keys;
    uint32_t *Expected;
    uint32_t *Output;
    uint8_t *Seen;
    unsigned N;
    size_t Bytes;
    RESULT *R;

    fprintf(stderr, "CompactPilot %s\n", F->Name);
    N = F->Count;
    Bytes = sizeof(*Keys) * N;
    Keys = Read(F->Id, "keys", Bytes);
    LoadPilot(F, &P);
    Expected = malloc(Bytes);
    Output = malloc(Bytes);
    Seen = calloc(N, 1);
    CHECK(Seen && Expected && Output);
    PhPilotMphfIndex32BatchScalar(&P, Keys, N, Expected);
    for (Index = 0; Index < N; Index++) {
        CHECK(Expected[Index] < N && !Seen[Expected[Index]]);
        Seen[Expected[Index]] = 1;
    }
    free(Seen);
    Runs[0].Stats = (RESULT){"CompactPilot_C_Prefetch", "Scalar", 1, FALSE};
    Count = 1;
    if (!LookupOnly) {
#ifdef X64_FLEET
        if (HasAvx(FALSE)) {
            Count += CompilePilot(F, &P, &Runs[Count], PerfectHashJitMaxIsaAvx2,
                                  "AVX2");
        }
        if (HasAvx(TRUE)) {
            Count += CompilePilot(F, &P, &Runs[Count], PerfectHashJitMaxIsaAvx512,
                                  "AVX-512");
        }
#elif defined(PH_HAS_ARM64_NEON)
        if (GraphHasNeon()) {
            Count += CompilePilot(F, &P, &Runs[Count], PerfectHashJitMaxIsaNeon,
                                  "NEON-staging");
        }
        if (RawDogPilotIsa(NULL, PerfectHashJitMaxIsaSve2) ==
            PerfectHashJitMaxIsaSve2) {
            Count += CompilePilot(F, &P, &Runs[Count], PerfectHashJitMaxIsaSve2,
                                  "SVE2");
        }
#endif
    }
    for (Pass = 0; Pass <= (VerifyOnly ? 0 : SAMPLES); Pass++) {
        for (Index = 0; Index < Count; Index++) {
            Row = (Index + Pass) % Count;
            R = &Runs[Row].Stats;
            R->Repetitions = Pass ? (500000u + N - 1u) / N : 1;
            memset(Output, 0xff, Bytes);
#if defined(_WIN32) || defined(__linux__)
            if (Pass) {
                ReadBenchCpu(&R->CpuSamples[Pass - 1].Before, TRUE);
            }
#endif
            Start = Pass ? Now() : 0;
            for (Repetition = 0; Repetition < R->Repetitions; Repetition++) {
                if (Row == 0) {
                    PhPilotMphfIndex32BatchPrefetch(&P, Keys, N, Output);
                } else {
                    Runs[Row].Batch(Keys, Output, N, Scratch);
                }
            }
            if (Pass) {
                R->Times[Pass - 1] = Now() - Start;
#if defined(_WIN32) || defined(__linux__)
                ReadBenchCpu(&R->CpuSamples[Pass - 1].After, FALSE);
#endif
            }
            CHECK(!memcmp(Output, Expected, Bytes));
        }
    }
    for (Row = 0; Row < Count; Row++) {
        Print(F, &Runs[Row].Stats, NULL);
        if (Row) {
            RawDogFreePilotCode(Runs[Row].Code.Address, Runs[Row].Code.Size);
        }
    }
    free(P.Pilots);
    free(P.Remap);
    free(Keys);
    free(Output);
    free(Expected);
}

int
main(
    int Argc,
    char **Argv
    )
{
    unsigned Index;
    BOOLEAN LookupOnly;
    BOOLEAN Make;

    if (Argc != 3) {
        fprintf(stderr, "usage: extra prepare|verify|bench|lookup FIXTURES\n");
        return 2;
    }
    Directory = Argv[2];
    LookupOnly = !strcmp(Argv[1], "lookup");
    Make = !strcmp(Argv[1], "prepare");
    VerifyOnly = !strcmp(Argv[1], "verify");
    CHECK(Make || VerifyOnly || LookupOnly || !strcmp(Argv[1], "bench"));
#ifdef _WIN32
    if (!Make && !VerifyOnly) {
        ConfigureWindowsCpu();
    }
#endif
    if (!Make && !LookupOnly) {
        for (Index = 0; Index < ARRAYSIZE(Fixtures); Index++) {
            RunHash(&Fixtures[Index]);
        }
    }
    for (Index = 0; Index < ARRAYSIZE(Pilots); Index++) {
        if (Make) {
            Prepare(&Pilots[Index]);
        } else {
            RunPilot(&Pilots[Index], LookupOnly);
        }
    }
    return 0;
}
