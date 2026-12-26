# sprout_world_sim

Deterministic world simulation systems for Sprout (ENGINE.md §5.2):

- **Water & buoyancy (`water`)**: multi-octave analytical Gerstner wave surfaces
  with steepness-bounded non-folding crests, exact analytical upward normals, and
  deterministic fixed-substep multi-point Archimedes buoyancy with implicit
  hydrodynamic drag.
- **Interactive vegetation (`vegetation`)**: deterministic spatial/temporal wind
  fields, damped 2D spring-pendulum foliage sway, radial actor trample push-bend
  deflection, and smooth spring-back recovery bounded by `max_bend`.
- **Weather & seasons (`weather`)**: `Spring`, `Summer`, `Autumn`, and `Winter`
  seasonal profiles with smooth transitions across `Clear`, `Overcast`, `Rain`,
  `Storm`, `Snow`, and `Fog` presets, plus integrated surface `wetness`
  accumulation/drying and `snow_cover` accumulation/melt.
- **Bounded destruction (`destruction`)**: integrity/threshold fracturing with
  deterministic velocity-scattered debris shards, gravity/ground bounce/sleep
  physics, lifetime expiry, and strict `max_shards` eviction (oldest sleeping
  shards evicted first).

Zero `unsafe` code. Depends only on `sprout_math`.

## Coordinate contract

Matches `sprout_math`: right-handed 3D (`+X` right, `+Y` up, `-Z` forward),
distances in metres, time in seconds, mass in kg, force in newtons, fluid
density in kg/m³.

## Verification

```sh
carrot fmt packages/world_sim
carrot check packages/world_sim
carrot lint packages/world_sim --deny-warnings
carrot test packages/world_sim
python scripts/unsafe_inventory.py
```
