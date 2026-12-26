# sprout_ragdoll

Deterministic ragdoll physics with validated angular swing/twist joint limits,
ground collision with friction and sleeping, partial physics hit reactions,
seamless animation-to-ragdoll blending, supine/prone get-up orientation
detection, and pop-free recovery for Sprout.

Zero `unsafe` code. Depends only on `sprout_math` and `sprout_animation`.

## Coordinate contract

Matches `sprout_math`:
- Right-handed 3D: `+X` right, `+Y` up, `-Z` forward.
- Distances in metres, angles in radians, mass in kilograms, impulses in N·s.

## Modules

- **`body`**: `RagdollError`, `JointLimit`, `RagdollBoneDef`, `RagdollParticle`,
  and `RagdollBody` (iterative substepped PBD distance + swing cone solver,
  swing-twist orientation clamping, ground collision with Coulomb friction,
  sleeping/waking, PD targets, and `write_to_pose`).
- **`blend`**: `RagdollMode` (`Animated`, `HitReaction`, `FullRagdoll`,
  `Recovering`), `GetUpOrientation` (`FaceUp`, `FaceDown`),
  `RagdollBlendConfig`, and `RagdollController` (`trigger_hit_reaction`,
  `trigger_hit_reaction_skeleton_bone`, `go_ragdoll`, `is_settled`,
  `detect_get_up_orientation`, `begin_recovery`, and `step`).

## Verification

```powershell
carrot fmt packages/ragdoll
carrot check packages/ragdoll
carrot lint packages/ragdoll --deny-warnings
carrot test packages/ragdoll
python scripts/unsafe_inventory.py
```
