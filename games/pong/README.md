# Sprout Pong

These are the fixed-step rules and portable replay for Sprout's two-player
Pong. To play first to seven, follow the [desktop launch and controls](../pong-desktop/README.md).
The desktop client consumes this package; it does not duplicate its rules.

```sh
carrot run games/pong
carrot test games/pong
```

The included [action recording](src/replays/rally.json) is replayed through
the same Sprout ECS world as a running game. Exact result: **487 ticks, left
3 : right 1**, rally in progress, paddle centers 1680 and 1200, ball
(3090, 1610), velocity (53, 17) in sixteenths of a logical pixel per tick.
The playfield is 320 × 180 logical pixels. The ball and each paddle have
actual generational ECS entities, not render-only dummy components.

At a fixed tick, sample the two signed vertical axes (negative is up). Serve
launches early; otherwise a new ball serves automatically after 30 ticks.
Reset restarts the match. The public `Match.advance(elapsed_ns,input)`
latches short presses and runs at 100 Hz with at most eight catch-up ticks.
Event-driven hosts can use `advance_actions` to preserve both short taps and
release/re-press transitions between frames. All simulation arithmetic is integer fixed point: paddle faces are swept,
grazing their edge counts as a hit, paddle contact/spin changes the outgoing
angle, the whole ball must cross a goal to score. Scoring and winning stop the
ball. A held reset does not repeatedly erase the next match.

The version-1 JSON recording contains run lengths in ticks. Axes are -1, 0
or 1; `serve` and `reset` are button states, not host repeat events.
`replay(text)` rejects oversized input, unsupported versions, zero-sized runs,
out-of-range axes and more than 36,000 total ticks. The parsed recording is
validated before simulation. [Renderer's separate 100,000-sprite GPU
benchmark and acceptance criteria](https://github.com/RicardoMilos7/Sprout/issues/26)
are not performance claims about this small match.

[Play or export Pong in a web browser](web/README.md): the browser adapter
statically links these same rules and replay; its Canvas2D host also works
without a GPU or audio device.
