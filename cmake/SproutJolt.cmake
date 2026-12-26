# Shared, verified Jolt pin for all Sprout native physics builds.
if(TARGET Jolt)
  return()
endif()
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
    GENERATE_DEBUG_SYMBOLS ENABLE_ALL_WARNINGS ENABLE_INSTALL ENABLE_OBJECT_STREAM DISABLE_CUSTOM_ALLOCATOR
    DEBUG_RENDERER_IN_DEBUG_AND_RELEASE PROFILER_IN_DEBUG_AND_RELEASE
    USE_SSE4_1 USE_SSE4_2 USE_AVX USE_AVX2
    USE_AVX512 USE_F16C USE_LZCNT USE_TZCNT USE_FMADD)
  set(${opt} OFF CACHE BOOL "" FORCE)
endforeach()
# Carrot links the static MSVC runtime. Archives built for the DLL runtime then
# leave unresolved __imp_* symbols (realloc, tolower) in every physics program.
set(USE_STATIC_MSVC_RUNTIME_LIBRARY ON CACHE BOOL "" FORCE)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
set(CROSS_PLATFORM_DETERMINISTIC ON CACHE BOOL "" FORCE)
FetchContent_MakeAvailable(sprout_upstream_jolt)
