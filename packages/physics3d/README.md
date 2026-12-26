# `sprout_physics3d`

Portable, deterministic, zero-`unsafe` 3D **editor/preview** collision and
simulation model, spatial casts, constraints, triggers, swept CCD, and
slope-aware 3D character preview. This is intentionally a platform-neutral
approximation; the production native rigid-body backend required by ENGINE
§5 is Jolt via [`sprout_physics.World3D`](../physics/README.md#unrestricted-native-3d-rigid-bodies).
The preview is not a claim of native Jolt or browser Jolt support (the latter
remains blocked by [Carrot #2117](https://github.com/RicardoMilos7/carrot/issues/2117)).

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
