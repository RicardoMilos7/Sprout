# sprout_procgen

Deterministic procedural generation node graphs for Sprout (M11 / ENGINE.md §13.3).
Generates reproducible terrain, connected BSP dungeons, slope-aware road
networks, building footprints, and distance-filtered prop scattering from
editable, JSON-serializable DAG node graphs while preserving hand edits and
supporting partial dirty-region regeneration.

All code contains zero `unsafe` blocks and depends only on `sprout_math`.

## Modules

- `noise.ct` — `ProcError`, `SeededRng` (SplitMix64 with unbiased `range_i32`
  and non-mutating `derive(salt)`), `derive_seed`, `derive_cell_seed`,
  `value_noise_2d`, `gradient_noise_2d`, `validate_fbm_params`, and `fbm_2d`.
- `graph.ct` — Bounds (`MAX_GRAPH_NODES = 256`, `MAX_GRID_SIZE = 256`,
  `MAX_SCATTER_POINTS = 16384`, `MAX_EVAL_BUDGET = 262144`), `ProcNodeKind`
  (`TerrainFbm`, `HeightClamp`, `HeightBlend`, `DungeonBsp`, `RoadNetwork`,
  `BuildingLots`, `ScatterProps`), `ProcNode`, and `ProcGraph` with CRUD
  helpers, deterministic Kahn topological sorting, cycle/missing-node/type
  validation, and canonical `to_json` / `from_json` round-tripping.
- `level.ct` — `CellKind`, `ScatteredProp`, `DirtyRect`, `HandEdit`,
  undoable `HandEditLayer`, `GeneratedLevel` with FNV-1a 64-bit
  `content_hash()`, budget-checked `generate_level`, and partial
  `regenerate_region` preserving outside cells, `LockCell` cells, and all
  hand edits.

## Verification

```sh
carrot fmt packages/procgen
carrot check packages/procgen
carrot lint packages/procgen --deny-warnings
carrot test packages/procgen
python scripts/unsafe_inventory.py
```
