# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
# Include at end of the staged repository root CMakeLists (native Windows).
add_executable(extra "${CMAKE_CURRENT_LIST_DIR}/extra.c")
target_include_directories(extra PRIVATE
    "${CMAKE_CURRENT_LIST_DIR}"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/PerfectHash"
    "$<TARGET_PROPERTY:PerfectHashOnlineCoreStatic,INCLUDE_DIRECTORIES>")
target_compile_definitions(extra PRIVATE
    "$<TARGET_PROPERTY:PerfectHashOnlineCoreStatic,COMPILE_DEFINITIONS>"
    _CRT_SECURE_NO_WARNINGS)
target_link_libraries(extra PRIVATE PerfectHashOnlineCoreStatic)
target_compile_features(extra PRIVATE c_std_11)
