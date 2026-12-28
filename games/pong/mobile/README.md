# Native mobile Pong

The Android and iOS adapters link the same `sprout_pong` Carrot game as the
desktop and browser builds. This profile renders opaque 320×180 sRGB pixels in
Carrot; the platform only presents the buffer and forwards touch/lifecycle.
It is not a WebView, Jolt or a GPU-performance demonstration.

Tap the middle third to serve. Touch the upper or lower half on either side to
move its paddle; two players can hold independently. A cancelled pointer only
releases its own control. The original fixed-step rules and score apply.

The project specifies an application ID and version in `sprout.mobile.json`.
Native calls are documented in [sprout_game.h](../../../cli/src/mobile_sdk/sprout_game.h).
The host owns the game on one UI thread throughout its lifetime, even when it
recreates its drawable. Frame capacity is measured in pixels, never bytes.
An invalid buffer is rejected before the game advances. Open/close a fresh game
on a genuine process restart; do not pretend that the OS persisted a match.

## Reproduce the portable gate

From the repository root on Linux, with the pinned compiler and a C compiler:

```sh
carrot test games/pong/mobile --locked --offline
carrot build games/pong/mobile --release --locked --offline -o /tmp/pong.a
cc -O2 -Wall -Wextra -Werror -Icli/src/mobile_sdk scripts/fixtures/mobile_game_smoke.c /tmp/pong.a -lm -ldl -lpthread -o /tmp/pong-check
/tmp/pong-check
```

This exercises the actual ABI: independent touches, short-buffer rejection,
pause/resume while exchanging the 57,600-pixel output, and a fresh game.
It is a host test, **not Android or iOS execution**.
