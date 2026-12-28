# Camera timeline on a running game

```sh
carrot run games/timeline-demo --locked
```

This headless example drives two real `sprout_game.Camera2D` components. A
runtime-only `Director` resource holds the bound timeline and player. Its
`ChangeKey` describes the cursor's logical state, not the curve scratch
buffers. At setup a scalar track binds to Camera2D's **reflected** `size`
field. A second vector track binds directly to the standard gameplay
`Transform.position`: the math and gameplay vector types are different, but
both have the expected XYZ shape. Each tick the two timelines are sampled
once and applied through ordinary mutable component queries;
the camera's other settings are not touched. One timeline event at 0.5 s
sends an ECS `CameraMark` event consumed by a separate gameplay system.

The executable checks the actual values via `Stage.inspect`: 24 size reads
over 12 ticks, from 10 to 7 to 4, with one camera active and one inactive.
It also checks what the drawing host receives: 16 changed camera nodes over
the eight moving ticks, 16 moved transforms ending at (2, 4, 0), no extra
node changes after playback ends, and exactly
one gameplay callback even though the clip affects two entities. No display,
browser or GPU is involved. Rebuild runtime-only bindings when constructing
a new game Stage; this example does not persist a director cursor on reload.
