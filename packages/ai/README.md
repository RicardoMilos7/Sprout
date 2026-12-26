# `sprout_ai`

Deterministic AI planning, perception, utility scoring, squad coordination, and time-sliced execution for Sprout (M17, ENGINE.md §5.4).

- **Zero `unsafe` code.**
- Uses `sprout_math.Vec3f` for positions and facing vectors.
- All containers and trees enforce explicit capacity bounds and finite-float validation.

## Modules

- `blackboard`: Bounded (`MAX_BLACKBOARD_KEYS = 256`) typed key-value store (`Bool`, `Int`, `Float`, `Vec3`, `Entity`) with monotonic revision tracking.
- `behavior_tree`: Flat index-based arena (`MAX_BT_NODES = 512`, `MAX_BT_DEPTH = 32`) with acyclic/tree validation, `Sequence`, `Selector`, `Parallel(N)`, `Inverter`, `Repeater(N)`, `Cooldown(sec)`, `Condition`, `Action`, per-node runtime state (`BtRunner`), `BtContext` dispatch interface, and per-tick `BtDebugTrace`.
- `utility`: Response curves (`Linear`, `Quadratic`, `Logistic`, `Step`), `UtilityConsideration`, `UtilityAction` with viability-gated inertia bonus, and `UtilityBrain` using compensated weighted geometric mean scoring with deterministic tie-breaking.
- `perception`: Sight FOV cone + line-of-sight gate, loudness-attenuated hearing, damage stimulus registration, and decaying bounded `MemoryRecord` storage (`MAX_MEMORY_RECORDS = 64`).
- `squad`: `SquadCoordinator` (distinct role assignment, high-confidence shared intel broadcast, exclusive 1:1 cover slot reservation with automatic release on death/removal) and `TimeSlicedAiScheduler` (strict `max_agents_per_frame` budget, `Combat > Alert > Idle` priority tiers, and age-based anti-starvation promotion).
- `errors`: Shared `AiError` enum.

## Verification

```powershell
carrot fmt packages/ai
carrot check packages/ai
carrot lint packages/ai --deny-warnings
carrot test packages/ai
python scripts/unsafe_inventory.py
```
