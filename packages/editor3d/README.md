# sprout_editor3d

Deterministic, zero-`unsafe` 3D editor authoring toolkit and replayable third-person demo for Sprout.

Integrates directly with `sprout_math`, `sprout_render3d`, and `sprout_physics3d` using right-handed world space (`+X` right, `+Y` up, `-Z` forward) and WebGPU clip depth `[0, 1]`.

## Modules

- **`viewport3d.ct`**
  - `ViewPreset` (`Perspective`, `OrthoTop`, `OrthoFront`, `OrthoRight`) and `SplitLayout` (`Single`, `TwoHorizontal`, `FourQuad`).
  - `EditorCamera3d`: fly, orbit, zoom, pan, `focus_on_bounds`, orthographic views, `ray_from_ndc`, and validated `to_camera(): Result<Camera3d, GraphicsMathError>`.
  - `GizmoAxis`, `GizmoSpace`, `SnapConfig` (`grid_step`, `angle_step_deg`, `surface_snap`, `vertex_snap`), and transform helpers (`apply_gizmo_translate`, `apply_gizmo_rotate_yaw`, `apply_gizmo_scale`).
  - `DebugViewMode` (`Lit`, `Colliders`, `Normals`, `Overdraw`, `ShadowCascades`, `NavMesh`).
  - `pick_closest_entity` (ray vs oriented bounding box with deterministic ID tie-breaking) and `select_in_box` (frustum marquee selection).
- **`authoring3d.ct`**
  - `BlockoutKind` (`Box`, `Ramp`, `Cylinder`, `Stairs`) and `SceneObject3d` with PBR materials and collision flags.
  - `TerrainBrush` (`Raise`, `Lower`, `Flatten`, `Smooth`), `TerrainGrid` heightfield with bilinear sampling and delta-based undo, and seeded `ScatterRule` / `generate_scatter_objects`.
  - `Editor3dCommand` and `Editor3dSession`: atomic command execution, full `undo()` / `redo()`, canonical JSON `save_json()` / `load_json()` round-trip (via official `json`), and direct projection via `build_physics_world()` and `build_render_queue()`.
- **`demo3d.ct`**
  - `ThirdPersonDemo`: authors a lit, collidable 3D courtyard (ground, perimeter walls, pillars, ramp, raised platform, stairs, emissive beacon, translucent glass panel, terrain sculpting, directional sun + point lights) solely through `Editor3dSession` commands, round-trips through JSON, and replays a deterministic third-person `CharacterController3d` + `OrbitRig` + `RenderQueue` run with a bit-exact FNV-1a checksum.

## Verification

```powershell
carrot fmt packages/editor3d
carrot check packages/editor3d
carrot lint packages/editor3d --deny-warnings
carrot test packages/editor3d
python scripts/unsafe_inventory.py
```
