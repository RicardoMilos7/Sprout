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
  any-state), `CrossfadeSnapshot`, `InterruptionMode`, and `AnimStateMachine`.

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
file import is tracked separately in [Carrot #2169](https://github.com/RicardoMilos7/carrot/issues/2169).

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
