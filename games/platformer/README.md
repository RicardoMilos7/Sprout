# Pea Steps

An original side-view platformer. The authored course is an ordinary, bounded
tile map: `P` spawns the player, `#` becomes solid static ledges, `C` is a seed,
`G` is the exit, `.` is air. Collect both seeds and reach the flag. Coordinates
in the file run downward; the runtime uses metres with +Y up. Adjacent solid
tiles in a row become one physics shape to prevent phantom catches at seams.

The course [source](src/art/pea-steps.course) and [credit/ID sidecar](src/art/pea-steps.course.sproutmeta)
are embedded and loaded through `sprout_assets`. No downloaded art, font or audio is needed.

## Deterministic playthrough

The headless executable uses **actual plane-constrained Jolt**, not a mock or a
second hand-coded collision solver. First build the [pinned physics bridge](../../packages/physics/README.md)
and make its installed archive directory visible to the native linker. From the repository:

```sh
carrot run games/platformer --locked --release
carrot test games/platformer --locked
```

The [recorded inputs](src/art/reference.replay.json) encode directions and button presses,
not positions. Jolt integrates a rotation-locked, continuous-collision player and
reports contacts in a bounded queue. Grounding uses supporting contact normals; a
four-tick coyote window and a five-tick jump buffer make ledge jumps forgiving.
Actual sensor contacts collect seeds and unlock the exit. A fall below the course
costs a life and returns you to the start; collected seeds survive a fall.

**Reference:** 271 fixed ticks at 60 Hz, three jumps, four ground contacts on
landing, both seeds, zero falls, goal reached near `(22.0092 m, 4.4 m)`.
The regression replays the inputs in two independent Jolt worlds, compares
their positions *every tick*, then checks this independent final result.
This headless result is not evidence that a human played a presented window.

For the playable game, controls, sounds and HUD, see the [desktop host](../platformer-desktop/README.md).
