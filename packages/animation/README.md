# sprout_animation

Runtime animation curves, reflected-property timelines, 2D sprite frame clips,
skeletal forward kinematics with blending, retargeting, morph weights, 1D blend
spaces, root motion extraction, analytical 2-bone IK, and cross-fading state
machines for Sprout. Zero `unsafe` code; depends only on `sprout_math`.

## Modules

- **`errors`**: Shared `AnimationError` enum and explicit resource limits
  (`MAX_KEYFRAMES`, `MAX_SPRITE_FRAMES`, `MAX_EVENTS`, `MAX_TRACKS`,
  `MAX_BONES`, `MAX_MORPH_TARGETS`, `MAX_BLEND_SAMPLES`, `MAX_STATES`,
  `MAX_TRANSITIONS`).
- **`curve`**: `Interpolation` (`Step`, `Linear`, `CubicHermite`), `EaseKind`,
  `Tween`, `ScalarTrack`, `Vec3Track`, `QuatTrack` (shortest-path slerp/nlerp
  with `O(log n)` binary search), and `f64`-intermediate unit quaternion math.
- **`clip`**: `SpriteFrameClip` (variable/uniform frames, `O(log n)` lookup,
  loop/clamp), `TimelineEvent`, `AnimationClip` (named reflected-property
  tracks + sprite clip + stably sorted events), and `ClipPlayer` (deterministic
  loop/clamp playback with exact boundary event ordering across multi-loop steps).
- **`skeleton`**: `BoneDesc`, `Skeleton` (acyclic validation, cached topological
  order, inverse bind matrices), `BonePose`, `SkeletonPose` (FK + skinning
  palette), `LayerMask`, `blend_poses`, `blend_additive`, `RetargetMap` /
  `retarget_pose`, `MorphWeights` / `blend_morph_weights`, `BlendSpace1D`,
  `extract_root_motion`, and `solve_two_bone_ik`.
- **`state_machine`**: `AnimState`, `AnimTransition` (priority, easing,
  any-state; both serializable), `AnimStateMachineData` (`build()` validates
  authored states/transitions and start index), `CrossfadeSnapshot`,
  `InterruptionMode`, and `AnimStateMachine`.

## Verification

```powershell
carrot fmt packages/animation
carrot check packages/animation
carrot lint packages/animation --deny-warnings
carrot test packages/animation
```

## Reusing the skinning palette

Allocate one workspace per active rig, then use its borrowed matrices rather
than allocating and dropping two new lists every frame:

```carrot
use sprout_animation.SkinningWorkspace
// skeleton is a validated Skeleton; pose is the current SkeletonPose.
let binds = skeleton.inverse_bind_matrices()?
let mut skinning = SkinningWorkspace.new(skeleton.len())?
skinning.evaluate(&pose, &skeleton, binds.as_slice())?
let matrices = skinning.skinning_matrices().unwrap()
// Use matrices until the next evaluate() call.
```

A failed update exposes neither partial world transforms nor a partial palette.
Length mismatches, bad quaternions and non-finite transforms fail closed, and
buffers can be reused after a corrected update. The original owning methods
remain available when the caller needs independent storage.

On Linux x64, pinned Carrot `857d02a0e024`, LLVM 23.1.8: a 192-bone rig across
201 measured Release frames (24 warmups, alternating evaluation order, all
16 components of every matrix compared outside timing) yielded median
**78.609 → 72.930 µs** (7.2% lower). p99 **106.741 → 109.605 µs** was
slightly worse under concurrent build load; do not infer a tail-latency win.
Raw measurements: [CSV](bench/skinning-linux-2026-12-26.csv). Reproduce with
`carrot run games/animation-bench --locked --release`.
The allocating comparator uses the improved exact-sized output allocation,
not the old growing-list path.

In the native Release metric test, one
and 1,000 evaluated frames both made **11 heap requests / 1,860 bytes**, all
in setup. No additional heap requests or bytes occurred in the reused-frame
path. This is measured CPU palette generation, not GPU skinning throughput.


### Direct affine bone transforms

Build the previous and current `games/animation-bench` Release executables
using the pinned toolchain and alternate their execution on the same logical
CPU. Each run compares all 192 matrices for 201 frames after 24 warmups.
The direct TRS implementation avoids two generic matrix multiplications by
scaling the three rotation columns and writing the translation column.
A separate oracle compares 1,024 varied finite poses with the old general
product, including negative and zero scales.

Eight CPU-0 paired executions: all eight reusable-path medians improved.
Pooled p50 **72.479 → 49.564 µs** (31.6% lower) and p99
**139.620 → 96.375 µs**; the owning-path p50 also fell **77.662 → 53.966 µs**.
The host was shared and one pair's after p99 was worse than its before value.
This measures CPU-side skinning preparation, not a graphics frame.
[All raw samples](bench/trs-linux-2026-12-26.csv). Native tests: 23/23 both profiles.

### Cubic rotation tracks

For authored XYZW rotation tangents use `QuatTrack.from_cubic(keys.as_slice())`.
Each `CubicQuatKeyframe` carries a timestamp in seconds, an in-tangent,
a unit rotation and an out-tangent. The tangents are signed derivatives of
four components, **not rotations**. Sampling applies the actual key interval
and normalizes the interpolated result, as specified by
[glTF 2.0 Appendix C.5](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#interpolation-cubic).
This does not require the official glTF file parser to support animations;
`import_character` of [sprout_asset_import](../asset_import/README.md) reads files.

Use `track.try_sample(t)?` to validate external data: a curve that interpolates
through the all-zero quaternion returns an error. For live playback, `sample`
and `sample_nlerp` hold the previous valid key at that instant. `Linear` still
chooses the shortest arc. With no supplied tangents, `CubicHermite` uses zero
derivatives rather than applying a spherical easing function.

### Catching up timeline events after a stall

`ClipPlayer.advance` delivers **all** events or returns `TooManyEvents`
without moving the cursor. It cannot silently lose gameplay callbacks after
a long stall; a caller that needs each callback can retry in smaller steps.
When an exact count is enough, `advance_detailed` advances the cursor,
returns the earliest `MAX_EVENTS` (4,096) in their original order, and reports
how many later events were omitted. Playback does not traverse each missed
loop. Impossibly large deltas/counts that cannot be represented precisely are
errors, not wrapped integers.

The native tests take a single step spanning 32,768 loops of a 1,024-event
timeline: 4,096 retained, **33,550,336 omitted**. They also preserve a
quarter-second phase after one billion event-free loops and compare 128
seeded stalls against fine-grained advances including tied timestamps and
events at both boundaries.

### Bind and sample a rig

`RigClip` binds translation, rotation, scale and morph tracks to explicit
indices once, not to strings each frame. Missing channels keep their bind
transform or authored morph default. Duplicate targets and keys outside the
clip duration are rejected. A failed sample exposes **neither** a partial pose
nor partial weights; correcting the time and sampling again works.

```carrot
// rest is a validated Skeleton; movement and bulge are Vec3Track and ScalarTrack.
let defaults: [f32; 1] = [0.0]
let mut clip = RigClip.new(&rest, 1.0, false, defaults[0..1])?
clip.bind_translation(0, movement)?
clip.bind_morph(0, bulge)?
let mut palette = SkinningWorkspace.new(rest.len())?
let inverse = rest.inverse_bind_matrices()?
clip.sample(0.5)?
palette.evaluate(clip.pose().unwrap(), &rest, inverse.as_slice())?
let vertex = point.deform(deltas.as_slice(), clip.morph_weights().unwrap(),
                          palette.skinning_matrices().unwrap())?
```

`SkinPoint` supports up to four weighted joints. Signed morph deltas are applied
in local space **before** the joint palette; use Z=0 for a cutout mesh. It is
a portable CPU reference, not a GPU draw call. A native test reconstructs the
[original animated GLB fixture's](../asset_import/src/fixtures/README.md)
one-joint leaf from its numeric values and checks the top vertex at **101**
times; a separate two-joint test distinguishes morph-before-skin from the
wrong transform order. This does **not** claim the upstream GLB decoder can
read the fixture. The Release metric probes for one vs 1,000 bound-pose,
palette and deformation frames both used **20 heap requests / 1,782 bytes**
including setup (buffer copies are not zero).


To draw the resulting pose instead of sampling one point on the CPU, use
[`MeshData.upload_skinned` and `ForwardRenderer.deform_mesh`](../render3d/README.md#gpu-deformation).
The [leaf demo](../../games/skin-demo/) checks the GPU's actual drawable
vertices against the reference above, then reads the rendered silhouettes.

### Apply a timeline directly to reflected component fields

Build a `BoundTimeline<T>` once for a concrete game component. Each track
uses its public Carrot field name, relative to the component. Dots descend
through nested records and zero-based fixed array elements (`points.2.x`).
The binder rejects unknown/private fields, incompatible channel types,
out-of-bounds slots, and conflicting writes such as `position` and
`position.x`. It never falls back to a best-effort partial assignment.

```carrot
let mut zoom = AnimationClip.new("approach".to_string(), 1.0, false)?
let curve = ScalarTrack.from_keyframes(List.from([
    ScalarKeyframe.new(0.0, 10.0), ScalarKeyframe.new(1.0, 4.0)
]), .Linear)?
zoom.add_scalar_track("size".to_string(), curve)?
let mut timeline = BoundTimeline<Camera2D>.new(zoom)?
timeline.apply(&mut camera, 0.5)? // updates the actual camera's size to 7
```

All curves, including strict quaternion interpolation, are sampled and
validated **before** changing the first field. Playback uses the bound field
routes and reusable value storage; no JSON, scene edit strings, or unsafe
offsets. `f32` / `f64`, `Vec3f` / `[f32; 3]`, and `Quatf` / XYZW
`[f32; 4]` have built-in adapters. Implement `TimelineScalar`, `TimelineVec3`
or `TimelineQuat` on your own value type for units or constrained properties.
Plain XYZ (or XYZW) records containing precisely those public floating-point
fields also work out of the box. Fields are matched by name, never by layout:
a vector curve can drive `sprout_game.Transform.position` directly even though
the gameplay ABI uses its own `Vec3`. Extra fields, private axes, nonnumeric
axes and mismatched vector/rotation arity are rejected. An explicit adapter
always takes precedence.
Setters receive a validated value and must be infallible. List indices and
optional fields are resolved against each live component before **any** write.
For example, `lights.1.energy` addresses the second element of a
`List<Option<Lamp>>`; None or a shorter list returns `MissingValue` without
growing the list or installing defaults. Only such dynamic routes need this
per-component check. Use `timeline.sample(t)?` once then
`timeline.apply_sample(target)?` for each entity. Equal wrapped or clamped
times reuse the sampled channels. A bad target does not invalidate the sample
for other entities; a bad curve or non-finite time does.

Keep `timeline.clip()` for `ClipPlayer` event delivery and sprite-frame
selection. Events remain separate from field assignments so applying one
sample to multiple entities need not deliver the event more than once.

See [the runnable camera timeline](../../games/timeline-demo/) for a real ECS system, inspector readback and event callback.

Two-target allocation probe (Linux x64, pinned Carrot 9a1bbdf1, Release):
one versus 1,000 varying samples applied to two components with nested
list/optional fields both made **10 heap requests / 936 bytes** including
setup. Buffer copies were 33 versus 2,031; this is a no-additional-heap result,
not a zero-copy claim. To repeat:

```sh
carrot test packages/animation --lib --release --metrics --format json --filter 'two target timeline allocation probe' --locked
```

### Aiming a limb and applying root motion

With a contiguous root, middle and tip, `pose.aim_limb(&skeleton, root, mid,
tip, target, pole, weight)` returns a new pose. Target and pole are positions
in the rig's model basis; only the two local rotations change. A positive
uniform ancestor scale is required; invalid hierarchy, non-finite targets
and mirrored/nonuniform ancestor scale are refused. Out-of-reach targets
are clamped by the analytical solve. A weight of zero preserves the pose.

For imported assets, use `Character.aim_limb_world` with the owning model
transform to aim using world coordinates. To apply translation yourself
(e.g. via a character controller), `RigClip.translation_delta` measures the
signed local displacement even over multiple loops or reverse playback.
`Character.root_motion` accepts a uniquely named root bone and transforms
the displacement through the object's world basis without adding its
position. `Character.in_place` holds just the root's authored translation
at the first key, so the visual pose does not repeat the controller's motion.

These low-level APIs do not themselves mutate an entity. For scene games,
the Model3D in-place root and RootMotion component described in
[the game guide](../game/README.md#root-motion-that-belongs-to-the-game)
consume authored translation on the fixed solver clock. The authoring
helper can extract exact step/linear/cubic keys from a Character; the
resulting plain component data is portable and independent of the import
and graphics pipelines. The low-level clip test covers reverse, one-shot
and million-cycle displacement. Nothing in these functions requires a
graphics provider.
