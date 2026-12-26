# sprout_streaming

Large-world coordinate partitioning, predictive cell streaming with persistent
entity handoff, per-platform residency budgets with quality degradation and LRU
eviction, and screen-space-error (SSE) LOD selection for Sprout.

The package contains zero `unsafe` code and depends only on `sprout_math`.

## Modules

- `world.ct` — `StreamingError`, `SectorCoord`, `WorldPos`, `CellState`,
  `CellHandoffEvent`, `WorldStreamerConfig`, and `WorldStreamer`.
  - Sector-relative `WorldPos` with canonical `[0, cell_size)` normalization
    and `i64` sector-subtracted `f64` delta/distance helpers so positions stay
    millimeter-accurate hundreds of kilometers from origin.
  - Strict hysteresis (`unload_radius > load_radius`), warm `ProxyOnly`
    demotion/promotion within `proxy_radius`, capped velocity-driven prefetch
    (`Prefetching` -> `Loaded` with zero duplicate `LoadCell`), and bounded
    per-frame load/unload budgets.
  - Persistent `u64` entity registry keeping the exact invariant that an entity
    is attached if and only if its home cell is `Loaded`, eliminating dangling
    references and duplicate spawns across high-speed traversal and teleports.
- `budget.ct` — `ResourceCategory`, `PlatformPreset`, `ResidencyBudget`,
  `ResidencyEntry`, `CategoryAccounting`, `PressureEvent`, and
  `ResidencyManager`.
  - Independent byte caps across `Textures`, `Meshes`, `Animation`, `Audio`,
    and `Scripts`, with `DesktopHigh`, `DesktopLow`, `Mobile`, and `Web`
    presets.
  - Relieves pressure by first downgrading quality tiers (`0 -> 1 -> 2`,
    halving resident bytes per step) of lowest-priority LRU unpinned
    non-in-flight entries before evicting.
  - Never evicts or downgrades `pinned` or `in_flight` resources; reports
    structured `CategoryAccounting` (including `over_budget`) for inspection.
- `lod.ct` — `MAX_LOD_LEVELS`, `LodLevel`, `LodChain`, `LodConfig`,
  `LodSelection`, and `select_lod`.
  - Validates 1..=8 levels with finite, non-negative, strictly increasing
    `geometric_error`.
  - Perspective screen-space-error selection with hysteresis deadband to prevent
    oscillation at threshold boundaries and smooth `[0, 1]` crossfading toward
    the next coarser level.

## Verification

```sh
carrot fmt packages/streaming
carrot check packages/streaming
carrot lint packages/streaming --deny-warnings
carrot test packages/streaming
python scripts/unsafe_inventory.py
```
