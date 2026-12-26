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

### Exact viewport selection

Use `EditorCamera3d.pick_ndc` for viewport picking rather than calling an
unbounded world ray. NDC uses `[-1, 1]`, positive Y up; the ray starts at the
near plane, stops at the far plane, returns the nearest geometric surface and
uses the exiting face if it starts inside an object. Hit distances are world
units measured from the near plane. Camera inputs outside the viewport or
invalid lens/pose combinations return `None`.

```carrot
use sprout_editor3d.{EditorCamera3d, PickableBounds3d}
use sprout_math.Vec3f

let camera = EditorCamera3d.default()
let bounds = [PickableBounds3d {
    id: 1,
    position: Vec3f.new(0.0, 0.0, 0.0),
    half_extents: Vec3f.new(1.0, 1.0, 1.0),
    yaw_deg: 0.0,
}]
let selected = camera.pick_ndc(0.0, 0.0, bounds[0..1])
```

Marquee selection intersects the actual oriented bounds with all six
homogeneous selection-frustum planes. It handles near/far clipping, edge-only
intersection, and enclosing objects (no requirement that a projected corner
lie inside). The bounded convex feasibility test has cheap center/outside
paths and clips at most 27 candidate edge lines or segments against the
selection planes for ambiguous intersections.
It returns unique sorted IDs and uses the camera's stable, unjittered
projection; selected objects are not presumed visible through occlusion. The
caller still supplies the candidates: exclude hidden or locked scene objects
before invoking it. This is yaw-oriented box selection, not mesh-triangle
GPU picking.

Local-space translation snapping quantizes the constrained displacement
before rotating it into world space. Disabled axes therefore remain fixed in
the local basis, even when the object has an off-grid initial location. Camera
focus fits both perspective axes, not just vertical FOV, and respects the
current clipping range; it returns false and keeps the previous state if the
box cannot fit. These contracts are exercised by headless regression tests,
not a claim of a native editor-window performance benchmark.

### Ordered viewport controls from window/input hosts

`ViewportGesture` is a small per-pane input adapter, not an independent editor
or scene. Create one for each `SplitLayout.panes()` result, pass the actual
`WindowEvent`s to `gesture.ingest(&event, &mut camera, candidates)`, and apply
returned `ViewportIntent.Selection` IDs to the owning editor's selection.
The same stream can be passed independently to `sprout_input.InputState` for
held/rebindable keyboard and controller actions. Do not infer the click's
location from the final frame cursor and coalesced button-edge flags: a press,
release and subsequent move may all occur in a single frame.

- Left drag previews a rectangle and emits a selection only on release.
  Click selects a clipped surface hit; Shift extends, Ctrl/Super toggles.
- Middle drag pans in camera space; right drag orbits; wheel zooms only the
  hovered pane. No OS calls or new GPU objects are required by the adapter.
- A press acquires exactly one half-open pane. Captured drags keep that
  pane through negative/outside pointer coordinates. Native cursor leave
  re-primes movement on re-entry and does not fabricate a new pointer sample.
- Focus loss, resize, DPI change and Escape cancel pending selection; a
  stale release cannot select an object. `set_rect` updates camera aspect
  and clears the old capture.

Host views still own layout, selection highlighting, snap settings, and
routing editor commands to the shared scene. The package tests dispatch actual
Carrot window event records (synthetic inputs); they do not prove physical
pointer capture behavior in a desktop window.
CPU diagnostic (`carrot bench packages/editor3d '3d marquee' --release
--sample-count 100`): AMD EPYC 9V74, nine logical CPUs, Debian 13 / Linux
6.18.64, 9.73 GiB RAM, Carrot dev `857d02a0e024` LLVM 23.1.8. Each of 100
samples includes creating 10,000 candidates and selecting, not a displayed
frame. The rotated near-miss workload checks zero hits; the grid checks 144.

| Workload | Prior plane triples median / p99 | Edge clipping median / p99 |
| --- | ---: | ---: |
| Grid | 3.948 / 7.341 ms | 4.298 / 4.577 ms |
| 10k diagonal near misses | 13.930 / 30.179 ms | 12.331 / 13.470 ms |

These are diagnostic before/after runs on the same shared VM but with changing
background load; not a controlled latency or universality claim. The algorithm
instead reduces the ambiguous intersection search structurally and passes an
independent top-view separating-axis oracle on 801 rotated boxes, as well as
near/far clipping, edge-only and enclosed-volume tests.

### Bounded atomic terrain strokes

Terrain creation validates the complete footprint, rejects dimensions whose
product exceeds 1,048,576 cells before multiplying/allocating, and refuses
collapsed or nonfinite world coordinates. Sculpting stages only affected
vertices in a conservative brush rectangle, reads untouched source heights
for smoothing, and commits only after every new height and undo delta can be
represented. On a failure (including an overflow at a later vertex), both
the entire terrain and the undo/redo history stay unchanged. Local brush work
no longer clones or scans the entire heightfield. Extreme but finite height
interpolation falls back to wide arithmetic when ordinary f32 subtraction
would overflow, preserving ordinary-range replay results. Scatter validates
the terrain, rejects overflowing ID ranges and unbounded counts, and checks
the generated material/bounds/transforms.

CPU diagnostic, same pinned Linux toolchain/VM and original workload:
64 localized radius-2.5 brush strokes on a 512×512 grid, including grid
construction and an assertion of all 1,344 edited vertices. Thirty measured
samples in Release:

| Method | Median | p99 (nearest rank) |
| --- | ---: | ---: |
| Prior full clone and scan | 31.469 ms | 35.998 ms |
| Sparse atomic plan | 0.396 ms | 0.988 ms |

[Raw benchmark batches and exact compiler/host receipt](../../benches/baselines/terrain-sparse-brush-linux.json).
This scenario is about **79.6×** faster by median; shared VM background
load was not isolated. A brush affecting the whole grid has different costs,
and these are not physical GPU frame measurements.
