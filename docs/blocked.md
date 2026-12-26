# Blocked work

A confirmed compiler/library gap belongs in RicardoMilos7/carrot as an issue with a minimal reproduction, expected/actual behavior, Carrot version, platform, impact and proposed direction. Link the Sprout issue and place `// BLOCKED(carrot#N): ...` at the affected source. Never silently weaken the acceptance gate.

| Upstream | Sprout work | Confirmed result | Resume plan |
| --- | --- | --- | --- |
| [carrot#2116](https://github.com/RicardoMilos7/carrot/issues/2116) | [Sprout #8](https://github.com/RicardoMilos7/Sprout/issues/8), native mobile GPU triangle | provider.py rejects Android ARM64, iOS ARM64 device and simulator on pin `831b822`; native Android presentation chain also absent | After merge, update pin; repeat provider probes, run real Android/iOS triangle and lifecycle tests. Browser spike continues independently. |
| [carrot#2117](https://github.com/RicardoMilos7/carrot/issues/2117) | [Sprout #9](https://github.com/RicardoMilos7/Sprout/issues/9), browser Jolt | wasm32-browser explicitly rejects `--link-lib` and C declarations even for a compatible freestanding wasm32 object | After merge, repeat minimal object ABI/link test, then validate actual Jolt browser build and runtime. Native Jolt remains independent. |
| [carrot#2118](https://github.com/RicardoMilos7/carrot/issues/2118) | [Sprout #8](https://github.com/RicardoMilos7/Sprout/issues/8), native mobile audio | `audio.detect_backend()` resolves to Null on Android/iOS; cross-target optimized IR returns zero for live device probe | Verify real playback/capture after merge. The spike uses Carrot PCM generation with platform host audio; no physical speaker claim. |

Unknown hardware/SDK availability is not by itself a compiler defect.
