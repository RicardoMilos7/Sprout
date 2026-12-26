# Sprout physics (M3)

The production 2D bridge shares M0's exact Jolt 5.3.0 source and SHA-256 pin
([CMake pin](../../cmake/SproutJolt.cmake)). Jolt is the only approved external
physics implementation. No Box2D, no native callback into arbitrary
Carrot game code. The [MIT notice](licenses/Jolt-MIT.txt) accompanies builds.

This package is being implemented under #30: persistent plane-locked worlds,
generation-checked body and joint handles, batched simulation/readback, native
contact queue, sensors, casts and debug outlines. The initial prototype uses
Jolt's single-thread job scheduler at the engine synchronization boundary;
integrating Jolt's dependency jobs into the engine's persistent worker queue
must be explicit, not disguised by invoking arbitrary Carrot callbacks.
