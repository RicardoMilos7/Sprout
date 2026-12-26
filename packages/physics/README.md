# Sprout physics (M3)

The production 2D bridge shares M0's exact Jolt Physics 5.3.0 source and
SHA-256 pin ([CMake pin](../../cmake/SproutJolt.cmake)); the
[MIT notice](licenses/Jolt-MIT.txt) accompanies builds. No Box2D, no native
callback into arbitrary Carrot game code.

## Native setup

```sh
python3 packages/physics/verify.py --build-dir ./packages/physics/build/desktop
```

This downloads the pinned archive (or add `--archive /path/to/jolt.tar.gz`;
the source hash remains mandatory), builds Jolt and the bridge static
archives, runs C/C++ ABI tests and verifies the Carrot API in both profiles.
CMake 3.20+, a C++17 toolchain and the pinned Carrot are needed. Windows uses
an x64 MSVC developer environment. Workspace CI may pass `--build-only`
then prepend the returned `stage/lib` directory to `LIBRARY_PATH` (Unix)
or `LIB` (MSVC) before normal workspace checks, builds and tests. The
archives are not committed; no local runtime DLL path is required.

## Public API

```carrot
use sprout_physics.{BodyDesc, BodyMotion, PhysicsExecutor, World2D, WorldConfig}

fn main() {
    let mut world = World2D.new(WorldConfig.standard()).unwrap()
    let mut floor = BodyDesc.box_at(0.0, -0.5, 6.0, 0.5)
    floor.motion = BodyMotion.Static
    world.spawn(floor).unwrap()
    let mut desc = BodyDesc.box_at(0.0, 5.0, 0.5, 0.5)
    desc.lock_rotation = true
    let body = world.spawn(desc).unwrap()

    let mut executor = PhysicsExecutor.new(4).unwrap()
    for _ in 0..180 {
        let report = world.step_parallel(&mut executor, 1).unwrap()
        if !report.complete() {
            panic("Physics capacity or contact queue exceeded")
        }
    }
    let now = world.body_state(body).unwrap()
    println("center {now.x},{now.y}; z={now.z}")
}
```

- **Plane:** Jolt's actual Plane2D degrees of freedom constrain translation
  to X/Y and rotation to Z. Characters can additionally lock rotation.
  Boxes are centered one-metre-thick prisms; circles are plane-locked
  spheres. Expose static, dynamic and kinematic bodies, density/friction/
  restitution/gravity scale, sleeping, CCD, velocity/impulse and teleport.
- **Unique handles:** world/slot/generation identity is checked before every
  use. World pointers are private, non-copyable and never borrowed by game
  code. A removed body invalidates its engine handle immediately; native
  BodyID reuse is deferred until a successful physics update drains old
  contacts. The small Jolt native sequence counter cannot revive a stale
  engine handle. Body removal retires attached joint handles as well.
- **Fixed step:** 1–16 ticks per call, 60 Hz. `step` uses Jolt's serial
  dependency scheduler. `step_parallel` borrows a reusable
  `PhysicsExecutor` (2–16 persistent **Sprout** workers). A private token
  batch coordinates Jolt Update and bounded ready-job pumps on those
  threads. Jolt barriers and retained ready references synchronize jobs.
  No extra native worker creation, no C→Carrot callback, no escaped
  world pointer or concurrently exposed mutable body state. Trace mode
  counts actual native dependency functions on non-coordinator workers;
  turn it off for timing and allocation measurements.
- **Batched I/O:** `read_bodies(handles.as_slice(), &mut states)` validates
  all identities before updating the prefilled reusable List. Contact
  snapshots are canonical by tick and body identity, with Begin/Stay/End
  and sensor flags; End can legitimately refer to stale handles. Use
  `read_contacts(offset, &mut contacts)` with preallocated initialized
  List slots, and honor the returned count. Nonzero report overflow or
  update_errors is an incomplete update, never a successful empty queue.
  Contact normals point from A toward the separating direction of B.
- **Joints/casts:** world-space distance-range and hinge-limit constraints,
  removed automatically when either body dies. Ray and circle shape casts
  are actual Jolt narrow-phase queries with optional sensor inclusion.
  Debug outlines batch transformed box edges and 24-segment circle
  approximations; they are not a full native solver debug visualization.
- **Allocation:** world construction reserves bounded contact cache and
  output capacity. A high-water temporary arena adapts during warmup to
  avoid large repeated Jolt scratch fallback; fallback remains measurable
  if bounds subsequently grow. `native_allocations` reports process-global
  successful Jolt requests; attribute deltas only with one live world,
  independently of Carrot operation counters and bridge setup memory.
  Engine mutex callback allocations remain tracked under Carrot #2125.
  No general zero-allocation game-loop claim.

No browser physics pass: [Carrot #2117](https://github.com/RicardoMilos7/carrot/issues/2117).
Mobile builds require like-target Jolt archives and native SDK linking;
the M0 Android linked proof is not an M3 device execution. Keep target
checks and hosted CI distinct from native runtime claims.

## Evidence and budget

Initial 12 native semantic tests passed, including real gravity and sleeping,
contact/sensor transitions, ray and circle casts, distance and hinge limits,
CCD, rotation lock, debug outlines, capacity errors, exact two-world replay
and 300 native BodyID recycling iterations. Native C/C++ tests passed 2/2;
the native pump diagnostic counted 804 dependency functions actually
executed on pump threads in a 256-body scene.

The `games/physics-bench` workspace consumer measures 5,000 active bodies,
201 timed frames, peak contacts, XY constraint, p50/p99/worst and missed
16.67 ms frames including batched readback. The first serial version failed
the budget; see its recorded numbers. Do not equate a synthetic scene or
shared-host sample with universal 60 FPS.
