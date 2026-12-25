# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
# Optional CMake overlay that compiles `extra` and `online` natively across
# Linux, macOS, and Windows using PerfectHash's exact internal target flags.

# A reused build directory can contain both flat and multi-config outputs.
# Always refresh the target path, including when LLVM has been disabled.
set(PH_BENCH_LLVM "")
if(TARGET PerfectHashLLVM)
    target_compile_definitions(PerfectHashLLVM PRIVATE _CRT_SECURE_NO_WARNINGS)
    set(PH_BENCH_LLVM "$<TARGET_FILE:PerfectHashLLVM>")
endif()

if(DEFINED PH_BENCH_HARNESS_DIR)
    if(EXISTS "${PH_BENCH_HARNESS_DIR}/extra/extra.c")
        add_executable(extra "${PH_BENCH_HARNESS_DIR}/extra/extra.c")
        target_include_directories(extra PRIVATE
            "${PH_BENCH_HARNESS_DIR}/extra"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/PerfectHash"
            "$<TARGET_PROPERTY:PerfectHashOnlineCoreStatic,INCLUDE_DIRECTORIES>")
        target_compile_definitions(extra PRIVATE
            "$<TARGET_PROPERTY:PerfectHashOnlineCoreStatic,COMPILE_DEFINITIONS>"
            _CRT_SECURE_NO_WARNINGS)
        target_link_libraries(extra PRIVATE PerfectHashOnlineCoreStatic)
        target_compile_features(extra PRIVATE c_std_11)
    endif()

    if(EXISTS "${PH_BENCH_HARNESS_DIR}/online.cpp")
        add_executable(online
            "${PH_BENCH_HARNESS_DIR}/online.cpp"
            "${PH_BENCH_HARNESS_DIR}/meta.c")
        set_property(SOURCE "${PH_BENCH_HARNESS_DIR}/meta.c" PROPERTY INCLUDE_DIRECTORIES
            "${CMAKE_CURRENT_SOURCE_DIR}/src"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/PerfectHash"
            "$<TARGET_PROPERTY:PerfectHashOnlineCoreStatic,INCLUDE_DIRECTORIES>")
        target_include_directories(online PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/include")
        set_property(SOURCE "${PH_BENCH_HARNESS_DIR}/meta.c" PROPERTY COMPILE_DEFINITIONS
            "$<TARGET_PROPERTY:PerfectHashOnlineCoreStatic,COMPILE_DEFINITIONS>")
        if(WIN32)
            target_link_libraries(online PRIVATE PerfectHashOnlineCoreStatic)
        else()
            target_link_libraries(online PRIVATE PerfectHashOnline)
            set_target_properties(online PROPERTIES
                BUILD_RPATH "$<TARGET_FILE_DIR:PerfectHashOnline>")
        endif()
        target_compile_features(online PRIVATE cxx_std_17 c_std_11)
    endif()
endif()

# Multi-config builds use --config Release. For a single-config generator
# use its actual build type, including a caller-supplied CMAKE_BUILD_TYPE.
if(TARGET extra AND TARGET online)
    # AOT can use a different toolchain. Record CMake's own identification
    # even when the generator does not export a compilation database.
    file(WRITE "${CMAKE_BINARY_DIR}/benchmark-compilers.txt"
         "${CMAKE_C_COMPILER_ID} ${CMAKE_C_COMPILER_VERSION}\n"
         "${CMAKE_CXX_COMPILER_ID} ${CMAKE_CXX_COMPILER_VERSION}\n")
    get_property(PH_MULTI_CONFIG GLOBAL PROPERTY GENERATOR_IS_MULTI_CONFIG)
    file(GENERATE OUTPUT "${CMAKE_BINARY_DIR}/benchmark-targets.txt"
         CONTENT "$<TARGET_FILE:online>\n$<TARGET_FILE:extra>\n$<TARGET_FILE:PerfectHashOnline>\n${PH_BENCH_LLVM}\n"
         CONDITION "$<OR:$<NOT:$<BOOL:${PH_MULTI_CONFIG}>>,$<CONFIG:Release>>")
endif()
