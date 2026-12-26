# sprout_nav

Deterministic 2D navigation mesh generation, A* pathfinding with guarded funnel
string-pulling and line-of-sight smoothing, local crowd steering with
deadlock avoidance and stuck detection, and debug overlay segment builders for
Sprout.

All coordinates use `sprout_math.Vec2f` (+X right, +Y up). The package contains
zero `unsafe` code.

## Modules

- `mesh.ct` — `NavError`, `NavPortal`, `NavPoly`, `NavMesh`, and
  `NavGridBuilder`. Builds bounded, deterministic axis-aligned convex polygons
  from a 2D walkable/blocked grid, wires exact shared portal edges, supports
  dynamic obstacle patching (`set_blocked`, `set_rect_blocked`,
  `patch_world_rect`, `clear_all`, `build_if_dirty` with monotonic `version`
  tracking), custom convex polygon meshes (`NavPoly.new`, `NavMesh.from_polys`,
  `NavMesh.from_polys_auto_link`), and geometry queries (`find_poly`,
  `nearest_walkable_point`, `segment_clear`, `raycast`, `bounds`,
  `total_walkable_area`, `connected_components`, `is_connected`).
- `path.ct` — `PathResult`, `PathOptions`, `find_path`,
  `find_path_with_clearance`, `find_path_nearest`, `find_path_with_options`,
  `path_length`, and `validate_path`. Runs deterministic A* search with a
  binary min-heap and `(f, g, poly_index)` tie-breaking, smooths corridors via
  a degeneracy-guarded funnel algorithm plus obstacle-validated line-of-sight
  shortcutting, and guarantees every emitted segment stays clear of obstacles.
- `steering.ct` — `NavAgent`, `CrowdConfig`, `CrowdTracker`, `CrowdReport`,
  `step_crowd`, and `step_crowd_tracked`. Snapshots agent state before stepping
  for deterministic, order-independent updates, adds right-hand tangential
  passing bias to resolve head-on corridor deadlocks, substeps large `dt`
  values to prevent tunneling, slides along X/Y against `NavMesh` walkability,
  runs a bounded walkability-checked depenetration pass, and reports stuck or
  repath-needed agents after dynamic obstacle changes.
- `debug.ct` — `DebugKind`, `DebugSegment`, `DebugStats`,
  `build_debug_overlay`, `build_debug_overlay_filtered`, `build_mesh_overlay`,
  and `count_debug_segments` for editor and remote inspection.

## Verification

```sh
carrot fmt packages/nav
carrot check packages/nav
carrot lint packages/nav --deny-warnings
carrot test packages/nav
python scripts/unsafe_inventory.py
```

## Repeated path searches

The ordinary `find_path*` functions automatically use compact A* state.
For many queries per frame, retain an independent `PathWorkspace` per worker:

```carrot
use sprout_nav.{PathOptions, PathWorkspace}
let mut scratch = PathWorkspace.new()
let route = scratch.find(&mesh, start, goal, PathOptions.default())
// Later queries, even on a newly rebuilt mesh, reuse scratch storage but never
// reuse an obsolete visited flag, score or portal. route still owns its points.
```

A workspace retains memory for the largest mesh it has searched (bounded by
mesh construction limits). Each search logically clears old records with a
fresh generation, including after rollover; it stores the predecessor's portal
index rather than copying all portal endpoints into a full-size array. Queries
still return independent owned waypoint lists and smoothing may allocate. Do
not share one mutable workspace between concurrent jobs.
[Benchmark and allocation measurements](bench/README.md).
