/*++
Copyright (c) 2026 Trent Nelson
SPDX-License-Identifier: Apache-2.0

Module Name:

    meta.c

Abstract:

    Verify both JIT state and the emitted batch instruction stream.
--*/
#include <PerfectHash/stdafx.h>
#include <PerfectHash/PerfectHashOnlineJit.h>
#include <PerfectHash/PerfectHashOnlineJitPrivate.h>

unsigned
InspectBatch(
    _In_ PH_ONLINE_JIT_TABLE *Table,
    _In_ unsigned Width,
    _In_ unsigned IsRaw,
    _Out_ unsigned *Lanes
    )
{
    PPERFECT_HASH_TABLE_JIT Jit;
    unsigned State;
    unsigned Index;
    PBYTE Code;
    BOOLEAN Vector;
    BOOLEAN Pointer;

    *Lanes = 0;
    Jit = Table->Table->Jit;
    if (!Jit || !Jit->Flags.Valid || Table->UsePrefetchBatch) {
        return 0;
    }
    State = 1;
    Vector = Width == 4 ? Jit->Flags.Index32x4Vector :
             Width == 8 ? Jit->Flags.Index32x8Vector :
             Width == 16 ? Jit->Flags.Index32x16Vector : FALSE;
    Pointer = Width == 4 ? Jit->Flags.Index32x4PtrCompiled :
              Width == 8 ? Jit->Flags.Index32x8PtrCompiled :
              Width == 16 ? Jit->Flags.Index32x16PtrCompiled : FALSE;
    State |= (Vector ? 2 : 0) | (Pointer ? 4 : 0);
    Code = (PBYTE)Jit->Index32BatchFunction;
    if (!Jit->Flags.Index32BatchCompiled || !Code) {
        return State;
    }
    State |= 8;
    if (!IsRaw || Width == 1) {
        return State;
    }

    //
    // RawDog maps at least one page per batch. Check the loop bound,
    // encoded multiply width and the branch back to the vector body.
    //

#if defined(__aarch64__) || defined(_M_ARM64)
    {
        ULONG Word;
        ULONG Count = 0;
        BOOLEAN Bound = FALSE;
        for (Index = 0; Index < 4096; Index += 4) {
            memcpy(&Word, Code + Index, 4);
            if (Word == (0xF100005Fu | (Width << 10))) {
                Bound = TRUE;
            } else if ((Word & 0xFFE0FC00u) == 0x4EA09C00u) {
                Count++;
            } else if ((Word & 0xFF00001Fu) == 0x54000002u &&
                       (Word & 0x00800000u) && Bound && Count >= Width / 2) {
                *Lanes = 4;
                return State | 16;
            }
        }
    }
#elif defined(__x86_64__) || defined(_M_X64)
    {
        ULONG Count = 0;
        BOOLEAN Bound = FALSE;
        for (Index = 0; Index < 4088; Index++) {
            PBYTE Op = Code + Index;
            if (Op[0] == 0x49 && Op[1] == 0x83 &&
                Op[2] == 0xFB && Op[3] == Width) {
                Bound = TRUE;
            } else if (Op[0] == 0xC4 && (Op[1] & 31) == 2 &&
                       Op[3] == 0x40 && (Op[4] & 0xC0) == 0xC0) {
                *Lanes = Op[2] & 4 ? 8 : 4;
                Count++;
            } else if (Op[0] == 0x62 && (Op[1] & 7) == 2 &&
                       Op[4] == 0x40 && (Op[5] & 0xC0) == 0xC0) {
                *Lanes = 16;
                Count++;
            } else if (Op[0] == 0x0F && Op[1] == 0x83 &&
                       Op[5] == 0xFF && Bound && Count * *Lanes >= 2 * Width) {
                return State | 16;
            }
        }
    }
#endif
    return State;
}
