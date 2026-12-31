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
  The engine's own job dispatch allocates nothing per frame.
  No general zero-allocation game-loop claim.

No browser physics pass. Carrot can now link freestanding WebAssembly objects;
Sprout still has to build Jolt and Box2D as such objects.
Mobile builds require like-target Jolt archives and native SDK linking;
the M0 Android linked proof is not an M3 device execution. Keep target
checks and hosted CI distinct from native runtime claims.

## Determinism

The same build, world and inputs give the same bodies and contacts, with any number of workers:
tests compare one thread with the engine's workers, and `games/physics-bench -- 3d` does so for
1,000 bodies over 780 steps. That needs the same order of spawning and removing, and a fixed step:
send inputs with their tick, not with the time of a drawn frame. Jolt is built with its
cross-platform option, but equal results on different systems or processors are not promised.
A step that reports an error may be half done, so do not go on from it in a replay.

## Evidence and budget

Initial 12 native semantic tests passed, including real gravity and sleeping,
contact/sensor transitions, ray and circle casts, distance and hinge limits,
CCD, rotation lock, debug outlines, capacity errors, exact two-world replay
and 300 native BodyID recycling iterations. Native C/C++ tests passed 2/2;
the native pump diagnostic counted 804 dependency functions actually
executed on pump threads in a 256-body scene.

The `games/physics-bench` workspace consumer measures 5,000 active bodies,
201 timed frames, peak contacts, XY constraint, p50/p99/worst and missed
16.67 ms frames including batched readback, and 1,000 active 3D bodies. On the
[reference PC](../../docs/reference-hardware.md) both budgets are met with the
engine's workers; 5,000 bodies on one thread are not. A synthetic scene says
little about a particular game.

## Unrestricted native 3D rigid bodies

`World3D` uses the **same pinned Jolt implementation** as `World2D`, with
all six degrees of freedom rather than the XY plane. There is one shared
Jolt registry and one allocator telemetry source, and the same reusable
`PhysicsExecutor` can run either world. The separate `sprout_physics3d`
package is an explicitly portable editor/preview model, not an alternative
native dynamics backend or evidence that browser Jolt works.

```carrot
use sprout_physics.{BodyDesc3D, BodyShape3D, PhysicsExecutor, PhysicsVec3, World3D, WorldConfig3D}

fn main() {
    let mut scene = World3D.new(WorldConfig3D.standard()).unwrap()
    scene.spawn(BodyDesc3D.static_body(
        PhysicsVec3.new(0.0, -0.5, 0.0),
        BodyShape3D.Box(PhysicsVec3.new(10.0, 0.5, 10.0)),
    )).unwrap()
    let ball = scene.spawn(BodyDesc3D.dynamic(
        PhysicsVec3.new(0.0, 4.0, -3.0),
        BodyShape3D.Sphere(0.4),
    )).unwrap()
    let mut jobs = PhysicsExecutor.new(4).unwrap()
    for _ in 0..180 {
        if !scene.step_parallel(&mut jobs, 1).unwrap().complete() {
            panic("incomplete 3D physics step")
        }
    }
    let state = scene.body_state(ball).unwrap()
    println("position = {state.position.x}, {state.position.y}, {state.position.z}")
}
```

- Right-handed coordinates (`+Y` up, `-Z` forward), world positions and
  velocities, normalized XYZW quaternions, angular velocity and impulses at
  world points; supported dynamic mass is 0.001–100,000 kg. Body orientation
  can be constrained (translations remain unrestricted) for simple actors.
- Real convex boxes, spheres and Y-local-axis capsules, static/kinematic/
  dynamic motion, sensors, material friction/restitution, gravity scale,
  sleeping, linear-cast CCD, transform updates and explicit wake.
- Generational world-scoped typed body and joint identities, all-or-none
  batched body reads, and bounded canonical copied 3D contact records.
  The joint/identity handling is shared with the 2D world, including
  deferred native BodyID recycling to protect old contact exits.
- Native Jolt distance-range, fixed and hinge constraints. Fixed constraints
  preserve the relative transform when created; distance anchors and hinge
  anchor/axis/limits are explicit world-space inputs. Removing either body
  retires the joint.
- Closest 3D ray and sphere cast, optional sensor inclusion and exact live
  body exclusion, with copied hit fraction/point/outward normal. The
  borrowed executor joins before any world mutation/readback/destruction.

### Native virtual capsule characters

`World3D.spawn_character(CharacterDesc3D.capsule_at(feet, radius,
half_cylinder))` creates an actual Jolt `CharacterVirtual` in the same
world. Its origin is the capsule's feet; local +Y is up. Game code calls
`move_character(handle, horizontal, jump_speed)` once per 60-Hz fixed tick,
then steps the world. The horizontal wish vector must have Y=0, and a
nonzero jump speed is applied only from current walkable ground. The native
controller integrates gravity, moving-platform velocity, walkable/steep
slopes, step-up, stick-to-floor, wall/ceiling collision and sensors (ignored
by the virtual collision checker). Controller contacts are refreshed before
using support, so a body removed this tick cannot grant a stale jump.
`CharacterState3D` exposes feet, requested/effective velocity, support
classification/normal and optional current rigid support handle. Its
`complete()` must be checked: false means the support refresh or latest Jolt
collision query exceeded its contact-hit bound. A truncated support refresh
refuses movement/jump. Jolt exposes only its latest collision-query flag,
not a complete history of intermediate ExtendedUpdate checks; complex terrain
still needs validation and simplified collision geometry.

Virtual character handles are distinct from rigid-body and joint handles.
At most min(body capacity, 256) coexist; the native character-versus-character
checker is a bounded brute-force list updated strictly by the coordinator,
not in parallel. Characters can push one another; update them in a stable
order for replay. They have no inner rigid body: ordinary world ray casts
and rigid-contact events do not enumerate virtual characters. Teleport
resets velocity and refreshes contacts; native overlap recovery is not a
safe placement oracle. Character query allocation traffic is not zero-guaranteed.

The `games/physics3d-demo` headless workspace consumer demonstrates this
public API and serial/parallel native replay, independently of the portable
editor preview. Native C tests cross a 0.25 m ledge (feet x=2.085, y=0.250),
walk a 20° ramp (x=3.436, y=1.227), reject a 60° ramp (x=1.192, y=0),
check wall/jump/sensor behavior and reject stale/foreign virtual identities.

### Native static triangle terrain

`World3D.spawn_static_mesh(MeshDesc3D.at(position), vertices, triangles)`
creates a real accelerated Jolt `MeshShape` from indexed `PhysicsVec3` and
`MeshTriangle3D` slices. The native bridge validates finite bounded vertices,
indices and nondegenerate faces before copying geometry; it retains no game
borrow. Triangle faces must be counterclockwise, since simulation uses
single-sided triangles. Jolt can sanitize duplicates. Per mesh limits are
262,144 vertices and source triangles; the world admits at most 1,048,576
source triangles including retired shapes whose old contact events have not
yet drained. This is static geometry, not a dynamic concave-body shortcut.

Mesh bodies participate in real ray/sphere casts, rigid-body collision and
virtual capsule ground/stair/slope queries. Contact events are canonical by
tick, handles, phase and geometry. Multiple native subshape contacts can
mention the same body pair, so an individual End is not automatically proof
that all contact between those two bodies ended. Tests reject out-of-range
and degenerate indexed triangles, mutate input buffers after spawn to prove
native ownership, cast a ray, land a rigid sphere and walk a virtual capsule
across a real triangle seam before retiring the mesh. The public 3D demo now
uses this terrain path instead of a box floor.

This is a native rigid-body, triangle-terrain and virtual-character
foundation, not full completion of ENGINE §5: compound colliders, vehicles,
ragdolls, soft bodies and full native solver-contact debug drawing remain
separate gaps.

For rendering collider diagnostics, `debug_triangle_count` and
`read_debug_triangles` accept a selected live body list and world-space AABB.
These traverse the actual Jolt shape tessellation (including native meshes
and transformed convex shapes), in fixed stack chunks, into initialized
caller-owned output slots. The count-only/preflight pass prevents partial
writes on insufficient capacity or stale handles. The rotated-box regression
checks the actual 12 transformed collider triangles and unchanged Jolt
allocation counters across readback. The mesh regression checks both actual
triangles at Y=0 after overwriting the caller's original mesh vertices.
Coarse culling may return triangles outside the requested box; this is shape
debug geometry, not solver-contact or virtual-character rendering. Browser linking
is still blocked by Carrot #2117. The C ABI suite verifies the native 3D
archive, mixed 2D/3D registration lifetime, true gravity at nonzero Z,
rotational response to off-center impulses, stale identity/batch safety,
native constraints and ray/sphere casts. Carrot tests add serial/parallel
trajectory parity, actual worker-function execution and event capacity
regressions. Desktop runtime and mobile SDK claims require their own tests.

### Tile bodies (2D)

`World2D.spawn_tiles(desc, tiles)` makes one static body of convex `TileShape`
parts, each with 3 to 32 corners in metres from the body. A part with `one_way`
only holds up what comes from above, for rigid bodies and virtual characters
alike. `set_tiles` gives the body other parts and wakes what lies on it. The body
keeps its handle, layer and mask. `tests/native_tiles.c` covers both.

### Explicit solver memory budgets (2D and 3D)

`World2D.new_with_limits(config, limits)` and `World3D.new_with_limits` let
callers choose `WorldLimits { max_body_pairs, max_contact_constraints,
scratch_initial_bytes }` for a known scene. `WorldLimits.standard(bodies)`
reproduces the conservative original defaults; ordinary `new()` is
unchanged. Limits are checked before native creation (1,024–262,144 pairs,
1,024–196,608 constraints, 1–384 MiB initial scratch). A dense-scene solver
capacity failure is reported through `StepReport.update_errors`, never
converted into a nominal successful update. The world may already have
advanced an incomplete step: do not treat it as a valid deterministic state.

`native_resources()` returns the actual configured solver pair/constraint
caps, retained scratch reserve and bridge contact-array bytes. These bytes
are not whole-process RSS. The adaptive scratch arena may grow above the
initial request. See the [5,000-body reference scene](../../games/physics-bench/README.md#explicit-solver-capacity-budgets)
for real matching-state memory evidence (42.5% lower process peak RSS with
explicit scene-specific limits) and honest tail-latency limitations.

### Load primitives in a batch

Both dimensions support `world.spawn_batch(descriptors.as_slice())` to
create multiple primitive bodies in one FFI crossing. Real Jolt bulk
broadphase preparation/finalization publishes the group; the returned
handles retain descriptor order even though Jolt reshuffles its internal
body-ID array. All input descriptors and available body-slot capacity are
checked first. An invalid suffix or exhausted/retired slot cannot leave a
partially spawned prefix. Retired IDs become available only after a normal
successful step. Jolt's fatal out-of-memory behavior is not replaced by a
fictional transaction guarantee. Static meshes, joints and virtual
characters use their respective native creation APIs.

```carrot
let descs = List.from([
    BodyDesc.circle_at(0.0, 3.0, 0.4),
    BodyDesc.circle_at(2.0, 4.0, 0.5),
])
let handles = world.spawn_batch(descs.as_slice()).unwrap()
```

The 5,000-body reference scene's [`spawn` benchmark](../../games/physics-bench/README.md#bulk-level-loading-real-public-api-batch-spawn)
measured 28.0× faster spawn + first Jolt Update across 17 alternating
pairs with exact ordered first-step state equivalence. Shape/body and
returned handle storage are intentionally allocated during creation; use
object pools where dynamic spawning is a hot gameplay concern.

### Authored collision layers, triggers, and timestep

Membership and acceptance are separate 32-bit bitsets. The defaults are
`layers = 1`, `mask = u32.MAX`. A solver contact requires both `(a.layers &
b.mask) != 0` and `(b.layers & a.mask) != 0`; a zero mask opts out. This is a
Jolt collision-group filter, not an event filtered after the solver has pushed
a body. Both `World2D` and `World3D` support `set_filter(handle, layers, mask)`
and `set_trigger(handle, enabled)` without replacing the body. Updated filters
invalidate cached contacts and wake affected bodies. Sensors report contacts
without applying impulses.

Use `ray_cast_filtered`, `cast_circle_filtered` (2D), or `cast_sphere_filtered`
(3D) for queries. After the ordinary origin/delta (and radius for sweeps), pass
`layers, mask, include_sensors=true, exclude=Option.None`. Filtering applies
**before** nearest-hit selection, so excluded bodies do not hide hits behind
them. `BodyHandle.key()` and `BodyHandle3D.key()` are suitable for maps scoped
to one world, not for serializing game identities. `step(ticks)` keeps the
existing 60 Hz simulation; `step_seconds(seconds)` advances a single fixed
step of a specified duration from 1 µs through 1 s. Use a constant timestep
suited to your game; changing it every rendered frame is not deterministic.

### Moving a virtual character

Planar `World2D` now supports the same Jolt `CharacterVirtual` solver as
`World3D`. Controllers handle walkable slopes, steps, moving support, jumping
and pushing. They aren't rigid bodies; use `CharacterHandle2D` or
`CharacterHandle3D` to address them. The 2D world rejects off-plane input and
constrains feet/velocity to XY (+Y up), even after a collision. Rigid 2D capsule
colliders use `BodyDesc.capsule_at(x, y, radius, half_cylinder)`, with a circle
when the cylinder length is zero.

```carrot
let mut world = World2D.new(WorldConfig.standard()).unwrap()
let hero = world.spawn_character(CharacterDesc2D.capsule_at(0.0, 3.0, 0.3, 0.4)).unwrap()
let dt: f32 = 1.0 / 90.0
world.set_character_filter(hero, 2, u32.MAX).unwrap()
let pose = world.move_character_seconds(hero, 2.0, 0.0, dt).unwrap()
let _ = world.step_seconds(dt).unwrap()
```

Pass horizontal speed in m/s and nonzero jump speed only on the jump edge.
A jump is applied only on grounded support. Check `pose.complete()` for a
truncated native contact query, `pose.ground()` for support, and
`pose.ground_body()` for the optional current body handle. Keep the final
`pose.feet` and `pose.velocity` in a save/reload; recreate the controller at
those feet, then call `set_character_velocity` before the next tick to avoid
resetting midair movement. Use 3D vectors for these same operations on
`World3D`. Controller layers apply to other controllers and rigid colliders;
triggers do not become supporting walls.

Both worlds expose `touching(a, b, tolerance_metres: 0.02)` to distinguish a
sleeping contact from actual separation. It asks Jolt about the current pair
of shapes, not just their bounding boxes, and respects both bodies' masks.
The tolerance is a distance in metres (0 for exact touching); it does not
predict a future collision. Stale or foreign handles are rejected.

### Oriented convex sweeps

`World2D.cast_box_filtered` / `cast_capsule_filtered` take a starting
position, displacement, dimensions in metres and an angle in radians.
Their `World3D` counterparts take a unit XYZW quaternion. Orientation is
fixed during translation (this is not continuous angular CCD). The exact
Jolt shape, including its rotated extent, participates in the narrow-phase
closest-hit collector. Layer/mask, sensor and excluded-body filtering is
applied before selection, just as for ray and sphere casts. Zero capsule
half-cylinder denotes a circle/sphere; invalid dimensions and stale handles
return explicit errors.

Games can call `PhysicsQueries.sweep` using the portable
`PhysicsSweep.box(plane, origin, displacement, half_extents, rotation)`
or `PhysicsSweep.capsule(plane, origin, displacement, radius, half_cylinder,
rotation)` constructor. Use degrees here, as for the scene Transform;
the enclosed `cast` can set layers, sensor inclusion or an excluded entity.
The result is a durable entity ID rather than a native handle.

Test with `python3 packages/physics/verify.py` and
`carrot test packages/game_physics --locked` after installing the verified
bridge and Jolt archives into the native library path.

### Model colliders

For an XYZ game entity with a `Model3D`, set its reflected `Collider.shape`
to `Model`. Static rigid bodies use the placed, indexed bind-pose triangles
(with mirrored winding repaired); dynamic/kinematic bodies use a real Jolt
convex hull. Texture pixels are not decoded by the collision importer. The
model is resolved inside the project, including local external glTF assets.
A missing/degenerate model, zero scale, XY body or hull above 4,096 unique
points fails with a source-specific error instead of silently substituting a
box. Keep detailed moving models within the hull budget or provide a simpler
mesh. Changing the model path or declared file revision replaces the native
shape; the normal transform/velocity/filter path keeps the body alive.
Skeletal and morph animation do not deform collision shapes.

`games/room-demo` uses the original scaled floor geometry as a GLB model
collider rather than manually matching a box. Native Linux exact-pin tests
exercise source revision replacement, shape ownership and actual Jolt contact,
including a moving model body built from an imported convex hull. The authored
room run walks on that floor in `play_physics`; other operating systems require
their own checks.

Studio exposes the Model shape in its collider inspector. The static collision
overlay samples the actual cached bind-pose triangles (up to 2,048 per model,
8,192 in a view); a moving body draws the convex hull outline cached from those
same placed points, with coplanar face diagonals folded away. The same overlay
is available in Play, with no file reads on the viewport path. When a Model
collider cannot be used, the Inspector card names the bounded reason before
launch: XY body, missing RigidBody or Model3D, missing model file, zero scale,
unreadable or invalid model, or a hull with fewer than four non-coplanar points
or more than 4,096 unique points. A native linked Stage regression additionally
creates the Model3D through reflected parts and settles a rigid body on its
floor, independently of the direct provider tests.
