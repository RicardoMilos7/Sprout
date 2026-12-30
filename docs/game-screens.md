# How game screens cross to the host

**Decision (2026-12-30, [#140](https://github.com/RicardoMilos7/Sprout/issues/140)):** a
game describes its screens as plain data. Only changes cross the boundary of its
library. The host (Studio's game window or the exported player) owns the Radish tree.

Measured in [spikes/game-screens](../spikes/game-screens/README.md) with 2,001 elements,
against Radish running inside the game's library:

- A changed row costs 1.8 ms in all instead of 3.5 ms, and 27 bytes instead of 68,043.
- Focus, scroll position and typed text stay through a live reload, because the tree
  that has them is not in the library that is swapped.
- A live edit of a tiny game is ready in 4.0 s instead of 6.2 s, because Radish is not
  built into the game again.
- Screen readers, keyboard, controller and `Screen…` nodes stay in one tree with one focus.

What it costs: a game can use only the elements that Sprout has a plain form of, not
every widget or drawing function of Radish. And a view that is made again in every
frame costs about 0.1 ms for 2,000 elements even when nothing changed, so a view may
only run when something it reads has changed.
