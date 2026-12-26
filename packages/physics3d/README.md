# `sprout_physics3d`

Portable, deterministic, zero-`unsafe` 3D rigid-body physics, spatial casts,
joints, triggers, swept CCD, and slope-aware 3D character control for Sprout
(advancing M6 issue #43 across desktop, web, and mobile).

## Coordinate Convention

Matches `sprout_math`: right-handed 3D (`+X` right, `+Y` up, `-Z` forward),
distances in metres, mass in kg, impulses in N·s.

## Modules

- `world3d`: generational `Body3dHandle` / `Joint3dHandle`, `MotionType3d`,
  `Collider3d` (`Sphere`, `BoxHalfExtents`, `Capsule`), `Body3dDesc`,
  `Joint3dKind` (`Distance`, `Spring`, `Fixed`), `TriggerPhase` (`Enter`,
  `Stay`, `Exit`), canonically ordered `Contact3dEvent`, spatial-hash
  broadphase, narrowphase resolution, swept CCD, sleeping/waking, and
  deterministic `World3d.step(dt)`.
- `queries3d`: `RayHit3d`, `raycast`, `sphere_cast`, and canonically sorted
  `overlap_sphere`.
- `controller3d`: `CharacterConfig3d`, `CharacterMoveResult`, and
  `CharacterController3d.move_and_slide(&World3d, desired_velocity, dt)` with
  walkable slope climbing, steep slope rejection/sliding, step-up ledges, wall
  sliding, and ceiling resolution.

## Verification

```powershell
$env:PATH = "C:\Users\Usuario\llvm23\bin;F:\projects\carrot\target\ci;$env:PATH"
$env:CARROT_PACKAGES = "F:\projects\carrot\packages"
carrot fmt packages/physics3d
carrot check packages/physics3d
carrot lint packages/physics3d --deny-warnings
carrot test packages/physics3d
python scripts/unsafe_inventory.py
```
