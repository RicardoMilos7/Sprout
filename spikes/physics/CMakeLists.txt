cmake_minimum_required(VERSION 3.20)
project(SproutJoltSpike LANGUAGES C CXX)
include(FetchContent)
# Accept a local copy of the exact archive for offline builds (the hash is still checked).
set(SPROUT_JOLT_ARCHIVE
    "https://codeload.github.com/jrouwe/JoltPhysics/tar.gz/0373ec0dd762e4bc2f6acdb08371ee84fa23c6db"
    CACHE STRING "Jolt Physics v5.3.0 source archive URL or local file")
if(POLICY CMP0135)
  cmake_policy(SET CMP0135 NEW)
endif()
FetchContent_Declare(sprout_upstream_jolt URL "${SPROUT_JOLT_ARCHIVE}"
  URL_HASH SHA256=834644d7e9dffee9be0220748015667649d3361611b01c7e6839a5eb58e89711
  SOURCE_SUBDIR Build)
# Link the bridge and Jolt statically; use the portable baseline, not the build CPU.
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
foreach(opt BUILD_SHARED_LIBS INTERPROCEDURAL_OPTIMIZATION OVERRIDE_CXX_FLAGS
    GENERATE_DEBUG_SYMBOLS ENABLE_ALL_WARNINGS ENABLE_INSTALL ENABLE_OBJECT_STREAM
    DEBUG_RENDERER_IN_DEBUG_AND_RELEASE PROFILER_IN_DEBUG_AND_RELEASE
    USE_STATIC_MSVC_RUNTIME_LIBRARY USE_SSE4_1 USE_SSE4_2 USE_AVX USE_AVX2
    USE_AVX512 USE_F16C USE_LZCNT USE_TZCNT USE_FMADD)
  set(${opt} OFF CACHE BOOL "" FORCE)
endforeach()
set(CROSS_PLATFORM_DETERMINISTIC ON CACHE BOOL "" FORCE)
FetchContent_MakeAvailable(sprout_upstream_jolt)

add_library(sprout_jolt STATIC native/sprout_jolt.cpp)
target_link_libraries(sprout_jolt PRIVATE Jolt)
target_compile_features(sprout_jolt PRIVATE cxx_std_17)
target_include_directories(sprout_jolt PUBLIC native)
set_target_properties(sprout_jolt PROPERTIES CXX_VISIBILITY_PRESET hidden
    VISIBILITY_INLINES_HIDDEN ON)
if(MSVC)
  target_compile_options(sprout_jolt PRIVATE /GR- /EHsc)
else()
  target_compile_options(sprout_jolt PRIVATE -fno-rtti)
endif()
install(TARGETS sprout_jolt Jolt ARCHIVE DESTINATION lib)
install(FILES licenses/Jolt-MIT.txt DESTINATION share/licenses/sprout_jolt)

include(CTest)
if(BUILD_TESTING)
  add_executable(sprout_jolt_abi tests/abi.c)
  target_link_libraries(sprout_jolt_abi PRIVATE sprout_jolt)
  add_test(NAME jolt_c_abi COMMAND sprout_jolt_abi)
  find_package(Threads REQUIRED)
  add_executable(sprout_jolt_parallel tests/parallel.cpp)
  target_link_libraries(sprout_jolt_parallel PRIVATE sprout_jolt Threads::Threads)
  add_test(NAME jolt_parallel_callers COMMAND sprout_jolt_parallel)
endif()
