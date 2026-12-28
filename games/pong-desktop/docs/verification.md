# Pong verification receipt

Verified on Linux x86-64 with Carrot `831b822ad5d1` against the root workspace lock.
The counters below refer to different things; a presentable physical window was **not** observed.

| Check | Result |
| --- | --- |
| `sprout run --release` from `games/pong` | 487 ticks, score 3:1, exact fixed-point transforms. |
| `sprout build --release` from `games/pong-desktop` | Desktop executable linked. |
| `carrot test games/pong --locked` (+ `--release`) | 8/8 each, including swept collisions, goals and catch-up. |
| `carrot test games/pong-desktop --locked` (+ `--release`) | 4/4 each, including 487 ticks through actual `WindowEvent` values. Event injection, not physical keyboard delivery. |
| AddressSanitizer + UndefinedBehaviorSanitizer native desktop test binary | 4/4. LeakSanitizer requires unavailable process tracing and was not claimed. |
| Seeded ASan `fuzz games/pong recording` | 10,000 mutations of valid and invalid action recordings, no crash, with leak checking disabled on this host. |
| Release browser Wasm rules replay on Node | Same 487 ticks, score and transforms. Does **not** port this desktop window/game to a web client. |
| Windows x64 and Apple Silicon macOS `check --all-targets --locked` | Cross-target source checks only. No local native execution on either. |
| Linux real offscreen GPU readback | wgpu-native with Mesa llvmpipe (software). Checked two frames, 7,200 letterbox pixels, paddles, score, ball, one draw. Captured raw `360×180×4` image SHA-256: `6cd71afecc3f798085240ab7caa9038c1c7be11817db9306748cd2cf1163b0ac`. |
| Linux `--smoke` with no display | Exit 1: no desktop display. Interactive play, scanout and physical hardware need a desktop session. |

On December 28, 2026 the game was also played in its real window on Windows 11
(Radeon RX 7800 XT, Dx12), from a new clone, with the CLI built from the same clone:
`sprout run --release` in `games/pong-desktop`. A script sent key messages to the
window and took pictures of it. **W** moved the left paddle up, **↓** moved the right one
down, both sides scored until the match ended 7:4, **Esc** and the close button each ended
the program with exit 0, and the match stood still while another window had the focus.
`sprout run` in `games/pong` ended at tick 487 with 3:1. No person held the keyboard.

See the [launch guide](../README.md) for reproduction. The [separate renderer probe](../../sprites-demo/README.md) measured 100,000 visible sprites; a software adapter does **not** meet 60 FPS, a Radeon RX 7800 XT does.
