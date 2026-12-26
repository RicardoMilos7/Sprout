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
`carrot run packages/animation --example skinning_frames --release`.
The allocating comparator uses the improved exact-sized output allocation,
not the old growing-list path.

In the native Release metric test (single codegen unit; carrot#2126), one
and 1,000 evaluated frames both made **11 heap requests / 1,860 bytes**, all
in setup. No additional heap requests or bytes occurred in the reused-frame
path. This is measured CPU palette generation, not GPU skinning throughput.
