# Blocked work

A confirmed compiler/library gap belongs in RicardoMilos7/carrot as an issue with a minimal reproduction, expected/actual behavior, Carrot version, platform, impact and proposed direction. Link the Sprout issue and place `// BLOCKED(carrot#N): ...` at the affected source. Never silently weaken the acceptance gate.

At the current pin (`9a1bbdf13357`) these Carrot bugs are worked around or waited for:

- [carrot#2165](https://github.com/RicardoMilos7/carrot/issues/2165): `match`, `if let` and `while let` on a view of a value without a name, such as `if let Option.Some(x) = make().first()`, read it after it was freed. Give the value a name first. Found by the address sanitizer in `Shapes.make`; a scan of the typed trees of Studio, the CLI and a game found no other place.
- [carrot#2158](https://github.com/RicardoMilos7/carrot/issues/2158): fixed on Carrot `main`; the names of a game's menus reach screen readers once it is released ([Sprout #108](https://github.com/RicardoMilos7/Sprout/issues/108)).
- [carrot#2164](https://github.com/RicardoMilos7/carrot/issues/2164): on macOS each reload of game code keeps a little memory.
- [carrot#2166](https://github.com/RicardoMilos7/carrot/issues/2166): C code linked into a page without the `gpu` package has 64 KiB of stack. The [browser Jolt spike](../spikes/physics/README.md#run-in-a-browser) brings a stack of its own.

Unknown hardware/SDK availability is not by itself a compiler defect.
