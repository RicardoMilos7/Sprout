# `sprout_templates`

Six small, original, licensed, deterministic, and tested game templates for Sprout (`ENGINE.md` §13.7, M12).

All templates use **100% original procedural/geometric assets** with zero third-party media and zero `unsafe` code, licensed under `MIT OR Apache-2.0`.

## Included Templates

| Template | Module | Fixed Hz | Key Mechanics |
| --- | --- | --- | --- |
| Platformer | `platformer.ct` | 60 | Fixed-step 2D physics, coyote time, jump buffering, AABB solid platforms, collectibles, hazard reset, goal reach |
| Top-Down | `top_down.ct` | 60 | 8-way normalized movement, dash with cooldown, tile wall sliding, enemy patrol/damage, key + exit win |
| First-Person | `first_person.ct` | 60 | Clamped yaw/pitch camera look, camera-relative WASD, jump/gravity, forward raycast switch/door interaction |
| Third-Person | `third_person.ct` | 60 | Orbit camera rig, character-aligned movement, smooth facing turn, sprint stamina, obstacle collision |
| 2D Puzzle | `puzzle2d.ct` | 60 | Deterministic Sokoban-style grid puzzle, pushable crates, walls, full move `undo()`, move counter, target win |
| Multiplayer | `multiplayer.ct` | 50 | 2-player authoritative server + client prediction/reconciliation on `sprout_net` under 150 ms latency & 5% loss |

## Verification

```powershell
carrot fmt packages/templates
carrot check packages/templates
carrot lint packages/templates --deny-warnings
carrot test packages/templates
python scripts/unsafe_inventory.py
```
