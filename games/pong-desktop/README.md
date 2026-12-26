# Sprout Pong: play on desktop

Two people, one keyboard, first to seven. The left paddle is mint; the right
one is orange. **W/S** moves the left paddle, **↑/↓** moves the right paddle.
**Space** serves early, **R** restarts the match, **Esc** exits. The moving
paddle and the contact point change the ball's outgoing angle. Ticks pause
while the window is unfocused; the camera fits the court as you resize.

![Pong, mint leading orange 3 to 1, with the ball moving through the right half of the court](docs/rally-487.png)

*Actual offscreen GPU readback of tick 487, not a mockup or a window screenshot.*

## Run from a clean checkout

1. Install the [pinned Carrot compiler and Sprout CLI](../../docs/development.md).
2. Install the checksum-pinned **wgpu-native v29.0.1.1** provider for your OS
   as described in the [viewport setup](../../spikes/viewport/README.md). Set
   `CARROT_WGPU_LIBRARY` to the actual library file, not just its directory.
   Use a desktop session with a working graphics driver, on Windows,
   Apple Silicon macOS or Linux with X11/Wayland. Missing native window or
   GPU initialization fails with an error; no invisible fallback pretends to
   have opened the game.
3. Run this from Sprout's checkout. The installed CLI builds and starts the
   current project:

   ```sh
   cd games/pong-desktop
   sprout run --release
   ```

   The equivalent command from the repository root is
   `carrot run games/pong-desktop --locked --release`. Art and input bindings
   are included in the executable; no working-directory-specific data copies.

## How the example fits together

| Piece | Public package | Example source |
| --- | --- | --- |
| Native window and present | `sprout_window` | [event loop](src/main.ct) |
| Physical keys → vertical actions, serve, reset | `sprout_input` | [bindings](src/controls.ct) |
| 100 Hz rules, score, collisions and replay | `sprout_pong`, `sprout_ecs`, `sprout_core` | [the actual match](../pong/src/game.ct) |
| Bounded import of the credited, embedded SRG1 color strip | `sprout_assets` | [palette loader](src/palette.ct), [asset metadata](src/art/court.srg.sproutmeta) |
| Pixel-snapped letterboxed court, score digits and sprites | `sprout_render2d` | [batch construction](src/scene.ct) |

The palette and seven-segment digit geometry were made for this example;
there are no copied sprites, fonts or sounds. The palette imports once, not
on every frame. The game retains one sprite batch and renderer, and never
reads GPU pixels during play. The separate offscreen verifier does read back.

## Three different checks

```sh
# No display or GPU. Both players score; native key events match the reference state.
carrot test games/pong --locked
carrot test games/pong-desktop --locked
carrot run games/pong --locked
# Needs a real GPU provider (software adapter is fine); no display required.
carrot run games/pong-desktop --locked --release -- --offscreen
# Needs an actual desktop surface. Must present a frame within the deadline.
carrot run games/pong-desktop --locked --release -- --smoke
```

A successful replay ends at tick **487**, score **3:1**. The offscreen check
reads the court, both paddles, both scores and ball in two frames. Neither
one alone verifies a visible window, native keyboard delivery or human play.
To save the same 360×180, tightly packed RGBA8 bytes, append a file path
after `--offscreen`; do not use a file you want to keep.

For the human check, move both paddles, score on both sides, resize, focus
a different window and return, restart and close. See the [100,000-sprite
renderer benchmark and measured timings](../sprites-demo/README.md) for
batch throughput; headless simulation speed isn't a GPU FPS claim.

[Verification receipt and exact limits](docs/verification.md)
