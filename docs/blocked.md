# Blocked work

A confirmed compiler/library gap belongs in RicardoMilos7/carrot as an issue with a minimal reproduction, expected/actual behavior, Carrot version, platform, impact and proposed direction. Link the Sprout issue and place `// BLOCKED(carrot#N): ...` at the affected source. Never silently weaken the acceptance gate.

At the current pin (`9a1bbdf13357`) these Carrot bugs are worked around or waited for:

- [carrot#2165](https://github.com/RicardoMilos7/carrot/issues/2165): `match`, `if let` and `while let` on a view of a value without a name, such as `if let Option.Some(x) = make().first()`, read it after it was freed. Give the value a name first. Found by the address sanitizer in `Shapes.make`; a scan of the typed trees of Studio, the CLI and a game found no other place.
- [carrot#2158](https://github.com/RicardoMilos7/carrot/issues/2158): fixed on Carrot `main`; the names of a game's menus reach screen readers once it is released ([Sprout #108](https://github.com/RicardoMilos7/Sprout/issues/108)).
- [carrot#2164](https://github.com/RicardoMilos7/carrot/issues/2164): on macOS each reload of game code keeps a little memory.

The table lists fixed gaps whose Sprout side is still open.

| Fixed upstream | Sprout work | What is left |
| --- | --- | --- |
| [carrot#2116](https://github.com/RicardoMilos7/carrot/issues/2116), [#2118](https://github.com/RicardoMilos7/carrot/issues/2118) | [Sprout #8](https://github.com/RicardoMilos7/Sprout/issues/8), native mobile triangle and audio | The [mobile probe](../spikes/platforms/mobile/README.md) uses the new surfaces and type-checks for both platforms. It needs a run on a device or simulator. |
| [carrot#2117](https://github.com/RicardoMilos7/carrot/issues/2117) | [Sprout #9](https://github.com/RicardoMilos7/Sprout/issues/9), browser Jolt | Build Jolt as a freestanding WebAssembly object, link it with `--link-lib`, and run it in a browser. |

Unknown hardware/SDK availability is not by itself a compiler defect.
