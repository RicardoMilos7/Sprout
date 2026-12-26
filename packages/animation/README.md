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
