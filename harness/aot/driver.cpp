// Copyright (c) 2026 Trent Nelson
// SPDX-License-Identifier: Apache-2.0

// All languages share a timer, fixture reader, and exhaustive reference checks.
// Scalar reduction matches the historical fleet's inlined XOR loop. Batch and
// scalar-store paths write a complete result array like the online harness.
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "../windows_cpu.h"
#else
#include <dlfcn.h>
#endif
#ifdef __linux__
#include "../linux_cpu.h"
#endif

using Clock = std::chrono::steady_clock;
using Word = std::uint32_t;
using Rows = std::vector<Word>;
using ReduceFn = Word (*)(const Word *, size_t, const void *);
using BatchFn = void (*)(const Word *, size_t, const void *, Word *);
using SingleFn = Word (*)(Word, const void *);

struct Case {
    const char *id;
    size_t n, elements, bytes;
    ReduceFn reduce;
    BatchFn batch;
};

template<class Element, auto Index>
static Word reduce(const Word *keys, size_t n, const void *data) {
    const auto *table = static_cast<const Element *>(data);
    Word acc = 0;
    for (size_t i = 0; i < n; ++i) acc ^= Index(keys[i], table);
    return acc;
}

template<class Element, auto Index>
static void batch(const Word *keys, size_t n, const void *data, Word *out) {
    const auto *table = static_cast<const Element *>(data);
    for (size_t i = 0; i < n; ++i) out[i] = Index(keys[i], table);
}

// The builder includes each unmodified export with a unique namespace name.
#include "cases.hpp"

template<typename T>
static std::vector<T> load(const std::string &path, size_t n) {
    std::ifstream input(path, std::ios::binary);
    std::vector<T> data(n);
    if (!input.read(reinterpret_cast<char *>(data.data()), n * sizeof(T)) ||
        input.peek() != std::char_traits<char>::eof())
        throw std::runtime_error("missing or malformed input " + path);
    return data;
}

struct Library {
#ifdef _WIN32
    HMODULE handle;
    explicit Library(const char *path) : handle(path ? LoadLibraryA(path) : nullptr) {
#else
    void *handle;
    explicit Library(const char *path) :
        handle(path ? dlopen(path, RTLD_NOW | RTLD_LOCAL) : nullptr) {
#endif
        if (path && !handle)
            throw std::runtime_error(std::string("cannot load ") + path);
    }

    template<typename Func>
    Func symbol(const std::string &name) const {
#ifdef _WIN32
        auto address = GetProcAddress(handle, name.c_str());
#else
        auto address = dlsym(handle, name.c_str());
#endif
        if (!address) throw std::runtime_error("missing symbol " + name);
        return reinterpret_cast<Func>(address);
    }
};

static constexpr int repeats = 8;
static constexpr int samples = 9;

template<typename Run, typename Check>
static void measure(const Case &c, const std::string &tier, const char *isa,
                    bool scalar, bool verify, Run run, Check check) {
    long long ns[samples]{};
#if defined(_WIN32) || defined(__linux__)
    CPU_SAMPLE cpuSamples[samples];
#endif
    for (int sample = -1; sample < (verify ? 0 : samples); ++sample) {
        for (int rep = 0; rep < repeats; ++rep) {
            if (sample < 0) {
                run();
            } else {
#if defined(_WIN32) || defined(__linux__)
                if (rep == 0) ReadBenchCpu(&cpuSamples[sample].Before, true);
#endif
                const auto start = Clock::now();
                run();
                const auto end = Clock::now();
#if defined(_WIN32) || defined(__linux__)
                if (rep == repeats - 1) ReadBenchCpu(&cpuSamples[sample].After, false);
#endif
                ns[sample] += std::chrono::duration_cast<std::chrono::nanoseconds>(
                                  end - start).count();
            }
            if (!check()) throw std::runtime_error(std::string(c.id) + " " +
                                                   tier + " output mismatch");
        }
    }
    std::cout << "{\"id\":\"" << c.id << "\",\"tier\":\"" << tier
              << "\",\"isa\":\"" << isa << "\",\"width\":1,\"is_vector\":"
              << (scalar ? "false" : "null")
              << ",\"queries\":" << c.n * repeats << ",\"status\":\""
              << (verify ? "verified" : "ok") << "\",\"samples_ns\":[";
    for (int i = 0; i < (verify ? 0 : samples); ++i) {
        if (ns[i] <= 0) throw std::runtime_error("clock resolution too low");
        std::cout << (i ? "," : "") << ns[i];
    }
    std::cout << "]";
#if defined(_WIN32) || defined(__linux__)
    if (!verify) PrintBenchCpu(cpuSamples, samples);
#endif
    std::cout << "}" << std::endl;
}

template<typename Element>
static void run_case(const Case &c, const std::string &base, const Library &dso,
                     const Library &rust, bool verify) {
    const auto keys = load<Word>(base + ".keys", c.n);
    const auto expected = load<Word>(base + ".expected", c.n);
    const auto table = load<Element>(base + ".table", c.elements);
    const Word sum = std::accumulate(expected.begin(), expected.end(), Word(0),
                                    [](Word a, Word b) { return a ^ b; });
    Rows out(c.n);
    auto run_reduce = [&](const std::string &tier, const char *isa, ReduceFn fn) {
        // XOR alone cannot prove correctness, especially on a permutation.
        // Also run this exact function once per key to verify every index.
        for (size_t i = 0; i < c.n; ++i) {
            if (fn(&keys[i], 1, table.data()) != expected[i])
                throw std::runtime_error(std::string(c.id) + " " + tier +
                                         " per-key mismatch");
        }
        Word acc = 0;
        measure(c, tier, isa, false, verify, [&] {
            acc = fn(keys.data(), keys.size(), table.data());
        }, [&] { return acc == sum; });
    };
    const auto run_batch = [&] {
        c.batch(keys.data(), keys.size(), table.data(), out.data());
    };
    const auto check = [&] {
        bool ok = out == expected;
        std::fill(out.begin(), out.end(), UINT32_MAX);
        return ok;
    };
    std::fill(out.begin(), out.end(), UINT32_MAX);
#if defined(AOT_SCALAR_STORE)
    measure(c, "AOT_CPP_Native_ScalarStore", "native", true, verify, run_batch, check);
#elif defined(AOT_PORTABLE)
    run_reduce("AOT_CPP_Portable_Scalar", "portable", c.reduce);
    measure(c, "AOT_CPP_Portable_Batch", "portable", false, verify, run_batch, check);
#else
    run_reduce("AOT_CPP_Native_Scalar", "native", c.reduce);
    measure(c, "AOT_CPP_Native_Batch", "native", false, verify, run_batch, check);
    const auto single = dso.symbol<SingleFn>(std::string("lookup_") + c.id);
    measure(c, "AOT_C_Shared", "native", true, verify, [&] {
        for (size_t i = 0; i < c.n; ++i) out[i] = single(keys[i], table.data());
    }, check);
    if (rust.handle) {
        const auto fn = rust.symbol<ReduceFn>(std::string("reduce_") + c.id);
        run_reduce("AOT_Rust_Inline", "native", fn);
    }
#endif
}

int main(int argc, char **argv) try {
    if (argc < 3 || argc > 5) throw std::runtime_error("run via run.py");
    const bool verify = std::string(argv[1]) == "--verify-only";
#ifdef _WIN32
    if (!verify) ConfigureWindowsCpu();
#endif
    Library dso(argc > 3 ? argv[3] : nullptr);
    Library rust(argc > 4 ? argv[4] : nullptr);
#if !defined(AOT_SCALAR_STORE) && !defined(AOT_PORTABLE)
    if (!dso.handle) throw std::runtime_error("missing C DSO");
#endif
    for (const Case &c : cases) {
        const auto base = std::string(argv[2]) + "/" + c.id;
        if (c.bytes == 2) run_case<std::uint16_t>(c, base, dso, rust, verify);
        else if (c.bytes == 4) run_case<Word>(c, base, dso, rust, verify);
        else throw std::runtime_error("invalid table width");
    }
    return 0;
} catch (const std::exception &err) {
    std::cerr << "AOT failure: " << err.what() << std::endl;
    return 1;
}
