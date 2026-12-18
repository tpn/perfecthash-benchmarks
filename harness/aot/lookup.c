/*++

Copyright (c) 2026 Trent Nelson
SPDX-License-Identifier: Apache-2.0

Module Name:

    lookup.c

Abstract:

    Compile a scalar C entry point per table into the shared library.

--*/

#include <stdint.h>

#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif

static inline
uint32_t
RotateRight(
    uint32_t Value,
    uint32_t Shift
    )
{
    return (Value >> Shift) | (Value << ((0u - Shift) & 31u));
}

static inline
uint32_t
Vertex(
    uint32_t Key,
    uint32_t Second,
    uint32_t Hash,
    uint32_t Fast,
    uint32_t Seed1,
    uint32_t Seed2,
    uint32_t Seed3,
    uint32_t Seed4,
    uint32_t Seed5,
    uint32_t Mask
    )
{
    uint32_t FirstMultiplier = Second ? Seed2 : Seed1;
    uint32_t LastMultiplier = Second ? Seed5 : Seed4;
    uint32_t Shift = (Seed3 >> (Second ? 16u : 8u)) & 31u;
    uint32_t SimpleShift = (Seed3 >> (Second ? 8u : 0u)) & 31u;
    uint32_t Value = Key * FirstMultiplier;

    if (Hash == 0u) {
        if (!Fast) {
            return (Value >> SimpleShift) & Mask;
        }
        Value = RotateRight(Value, SimpleShift);
    } else if (Hash == 2u || Hash == 3u) {
        Value = RotateRight(Value, Shift);
        if (Hash == 3u) {
            Value *= LastMultiplier;
        }
    } else if (Hash == 4u) {
        Value = (Key ^ (Key >> Shift)) * FirstMultiplier;
    } else if (Hash == 5u) {
        Value = (Value ^ (Value >> Shift)) * LastMultiplier;
    }
    if (Fast) {
        return (uint32_t)(((uint64_t)Value * Mask) >> 32u) + Second * Mask;
    }
    return Value >> (Seed3 & 31u);
}

#define DEFINE_LOOKUP(Id, Type, IndexMask, ...)                  \
    EXPORT                                                       \
    uint32_t                                                     \
    lookup_##Id(                                                 \
        uint32_t Key,                                            \
        const void *Data                                         \
        )                                                        \
    {                                                            \
        const Type *Table = Data;                                \
        uint32_t First = Vertex(Key, 0u, __VA_ARGS__);           \
        uint32_t Second = Vertex(Key, 1u, __VA_ARGS__);          \
                                                                 \
        return (Table[First] + Table[Second]) & IndexMask;       \
    }

#include "cases.h"
