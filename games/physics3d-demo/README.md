# Native Jolt 3D reference replay

Prepare the pinned native archives using `packages/physics/verify.py`, and
set `LIBRARY_PATH` or MSVC `LIB` to the staged directory before running:

```sh
carrot run games/physics3d-demo --locked --release
carrot test games/physics3d-demo --locked --release
```

This headless scene uses only `sprout_physics`'s public API. The actual Jolt
CharacterVirtual controller walks through a sensor, climbs a step, stops at
a wall, jumps, and travels along that wall in the distinct Z axis. Real Jolt
rigid bodies settle under gravity on a real indexed Jolt triangle mesh. The deterministic oracle checks the step,
wall, jump, final feet/ball transforms, and verifies exact same-host serial
versus persistent engine-worker trajectories with actual native function
executions on pump workers. Neither a screenshot nor a portable preview is
substituted for native simulation. No display, renderer or mobile device is
exercised by this demo.

Observed Linux x86-64 native release, Carrot `857d02a0e024` / Jolt 5.3.0:

```text
native_jolt3d ticks=360 stair_height=0.24999999 wall_x=4.5299997 jump_height=1.2328755
feet=4.5299997,0.000000044703548,-1.9999994 ball=-6,0.4,-7 grounded=true actual_worker_jobs=6074
```

The job execution count is scheduling-dependent, so the oracle requires a
positive count, not the exact observed 6,074. It compares transforms exactly
between the same local serial/parallel native runs, plus tolerance bounds for
physical outcomes; it does not assert cross-platform byte-identical floats.
