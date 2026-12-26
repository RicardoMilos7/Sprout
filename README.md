# Sprout

A 2D and 3D game engine written in [Carrot](https://github.com/RicardoMilos7/carrot).
The project is at the foundation stage, not a released engine. The
[engine plan](ENGINE.md) defines the milestones and acceptance gates. Follow the [roadmap](docs/roadmap.md) and [verified progress](docs/progress.md).

The first package, `sprout_core`, has no package dependencies. Its fixed-step
clock lets a game or headless replay supply elapsed nanoseconds and choose how
many simulation steps may run per frame. Excess full steps are reported, not
left in an unbounded queue.

With the [pinned compiler](docs/development.md):

```sh
carrot test . --workspace
carrot run packages/core --example fixed_clock
# ticks 3; dropped 2; remainder 3000000 ns
```

[Core source](packages/core/src/clock.ct) · [Runnable example](packages/core/examples/fixed_clock.ct) · [Development setup](docs/development.md)

## Available packages

- [Core](packages/core/README.md): fixed and variable updates, checked runtime
  handles, persistent world IDs and bounded per-frame storage.
- [Math](packages/math/README.md): right-handed 2D and 3D affine transforms,
  checked inversion and the [runnable headless demo](games/math-demo/src/main.ct).
