# Blocked work

A confirmed compiler/library gap belongs in RicardoMilos7/carrot as an issue with a minimal reproduction, expected/actual behavior, Carrot version, platform, impact and proposed direction. Link the Sprout issue and place `// BLOCKED(carrot#N): ...` at the affected source. Never silently weaken the acceptance gate.

Nothing in the engine is blocked upstream at the current pin (`548149280f38`). The table lists fixed gaps whose Sprout side is still open.

| Fixed upstream | Sprout work | What is left |
| --- | --- | --- |
| [carrot#2116](https://github.com/RicardoMilos7/carrot/issues/2116), [#2118](https://github.com/RicardoMilos7/carrot/issues/2118) | [Sprout #8](https://github.com/RicardoMilos7/Sprout/issues/8), native mobile triangle and audio | The [mobile probe](../spikes/platforms/mobile/README.md) uses the new surfaces and type-checks for both platforms. It needs a run on a device or simulator. |
| [carrot#2117](https://github.com/RicardoMilos7/carrot/issues/2117) | [Sprout #9](https://github.com/RicardoMilos7/Sprout/issues/9), browser Jolt | Build Jolt as a freestanding WebAssembly object, link it with `--link-lib`, and run it in a browser. |

Unknown hardware/SDK availability is not by itself a compiler defect.
