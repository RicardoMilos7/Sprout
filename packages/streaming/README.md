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

## Bounded world traversal

The active cell region and its single predictive region are enumerated as
unique clipped sector coordinates, including at the signed 32-bit endpoints.
Candidate sorting uses exact widened squared distances; public
`SectorCoord.squared_distance` saturates to `i64.MAX` if the exact answer does
not fit. `MAX_STREAM_LOAD_RADIUS` (32) bounds explicit cubes to at most 65³
cells per center. `WorldStreamerConfig.new` rejects larger load radii, and
`update` leaves existing residency unchanged when given an invalid directly
edited configuration. Unload and proxy radii are not limited by this cube cap.

A fully settled frame remembers the viewer/predicted sector and radii. When
that key is unchanged, and no queued loads or deferred unloads remain, another
frame does no catalog work or allocation. Crossings, predictive-region or
radius changes and unfinished work still take the normal path. Immediate
entity registration and unregistration preserve attachment invariants.
[Matched traversal and settled-world benchmark](bench/README.md).

For per-camera selection at scale, see the [world-scale LOD sweep](bench/LOD.md)
with verified output, before/after timings and process memory.

### One stable entity, one set of runtime services

Use `WorldServiceLeases<T>.new(max_attached)` on the simulation thread. `T` can
own navigation state, a physics body handle, an AI registration and an audio
voice for the same stable entity ID. Pass **every** event from
`WorldStreamer.update`, `register_entity`, and `unregister_entity` to
`leases.apply(serial, event, &mut host, acquire, release)` in emission order.
Serials start at one. Replay is inert; a gap, stale cell, full table, or failed
acquisition leaves both the registry and its cursor unchanged. Retry that
event before consuming later ones. An acquisition callback must roll back
any partial subsystem work on failure. The exclusive release callback takes
ownership once. Prefetch/proxy cell events do not spawn physical entities.
Unregister remaining entities and apply their events before destroying the
host. Keep persistent gameplay data by **entity ID**, never by a reclaimed
native handle.

### Budget distant actor work

Keep one `ServiceActor` per **unique** stable ID. A `ServiceQuality` preset
provides hysteresis bands in metres, per-category cadences and hard maximum
grants per simulation tick. Call each actor's `update_distance`, then
`ServiceWorkScheduler.plan(&quality, &mut actors, &mut grants)` once per tick.
The output reuses capacity and identifies the actor, category, tier, and exact
elapsed ticks for that actor/category. Each category advances its own fair
round-robin cursor; an overdue actor remains due, even when its first slot
was denied. Retain each row's state across moves and use a stable roster
order where possible. New, removed or copied rows are the game's
responsibility. Customize caps with `ServiceQuality.new`; a cap of zero
explicitly disables that category.

Grants are for **presentation and optional work**: sample animation at elapsed
simulation time, refresh a distant physics proxy, reconsider AI priority, or
update a spatial voice's parameters. Never skip the authoritative physics
step, player input, required gameplay transitions, or audio callback. The
[native distance-work gate](../../spikes/world-services/README.md#distance-work-gate)
runs all four real engine packages and compares full-rate/desktop/web/mobile.

### Keep memory under a budget while reading

`ResidencyManager` counts what the game tells it. To be under the budget at
every moment, count a file before reading it:

1. `begin_frame(frame)`, then `touch_at` what is in use. What was not used since
   goes first, all of it, before anything in use gets worse.
2. Ask `has_room(category, bytes, used)`. It looks only at what was used before
   `used`, so something far away never takes memory from something near.
3. Reserve with `register_tiers` or `update_quality`, with `in_flight` set, and
   free what the returned events name. `register_tiers` takes the real size of
   each quality; without it a downgrade counts as half.
4. When the file is there, clear `in_flight`.
