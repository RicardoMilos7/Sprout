# sprout_characters

Expressive character systems with LOD degradation and per-character budgets for Sprout (ENGINE.md §5.1, M16 / #81).

## Modules

- **`face`** — `Viseme` (9 canonical mouth shapes), `FacialRig` (named FACS-style blendshapes clamped to `[0, 1]`, typed expressive channels, autonomous deterministic blinks & micro-saccades within anatomical gaze limits), and `LipSyncSolver` (audio envelope + low/mid/high formant energy mapped through critically-damped smoothing with zero NaN and zero overshoot).
- **`sim`** — `HairMode` (`Strands`, `Cards`, `Static`), `HairStrand` (Verlet/PBD chain with root pin, gravity, wind, damping, segment length constraints), `HairSystem` (clean LOD degradation `Strands` -> `Cards` -> `Static`), `SphereCollider`, and `ClothGrid` (NxM PBD grid with top-row pins, structural + shear constraints, wind + gravity + sphere body collision, and bounded iteration counts).
- **`lod`** — Validated `SkinSssProfile` and `EyeParams`, `CharacterLodTier` (`Hero`, `Near`, `Mid`, `Far`), `CharacterBudget`, `SceneCharacterBudget`, and `CharacterLodController` enforcing hard global vertex, bone, hair strand, cloth node, SSS, and lip-sync caps across crowds of 50+ characters.

## Coordinate Conventions

Matches `sprout_math`: right-handed 3D (`+X` right, `+Y` up, `-Z` forward), distances in metres, angles in radians, time in seconds.

## Safety & Determinism

- Zero `unsafe` code.
- Deterministic PRNG for autonomous blinks and eye micro-saccades.
- All simulation solvers clamp `dt`, bound iteration counts, and reject or sanitize non-finite inputs.
- All tests run with Carrot's checking allocator and leak detector.

## Verification

```powershell
carrot fmt packages/characters
carrot check packages/characters
carrot lint packages/characters --deny-warnings
carrot test packages/characters
python scripts/unsafe_inventory.py
```
