# Sprout development progress

The roadmap and acceptance gates are in [ENGINE.md](../ENGINE.md). Start each session by checking [blocked work](blocked.md) and the [friction log](friction-log.md). Only tested features count as implemented; a closed issue is not a substitute for its gate.

## M0 — bootstrap (in progress)

| Task | Evidence / remaining gate |
| --- | --- |
| [#2 Workspace & pin](https://github.com/RicardoMilos7/Sprout/issues/2) | Done: verified Carrot 0.12.1 dev (`831b822ad5d1`, LLVM 23.1.8 on x86-64 Linux); edition-2027 workspace; public clock example. |
| [#3 Roadmap/milestones](https://github.com/RicardoMilos7/Sprout/issues/3) | 95 distinct tracking issues created and verified (20 milestone gates, 75 tasks; acyclic 270 dependency references). Native GitHub milestone objects require an authenticated creation interface not available through the current connection; parent issues preserve exact gate/dependency order meanwhile. |
| [#4 CI](https://github.com/RicardoMilos7/Sprout/issues/4) | Desktop Linux, Windows, Apple Silicon macOS; debug/release, supported sanitizers, unsafe inventory, paired benchmarks; dedicated reload and browser jobs. Hosted results pending. |
| [#5 Build baseline](https://github.com/RicardoMilos7/Sprout/issues/5) | Done: 21 paired builds, empty target median/p99 497.88/1053.43 ms, no-change 52.11/80.42 ms. See [raw baseline](../benches/baselines/m0-build-linux.json) and [host receipt](reference-hardware.md). |
| [#6 Reload](https://github.com/RicardoMilos7/Sprout/issues/6) | Linux 1,000 debug and 10,000 release real image swaps, flat measured memory and sole image maps; seven rejected replacement probes preserved the active game. Other native OS runs pending CI. |
| [#7 Viewport](https://github.com/RicardoMilos7/Sprout/issues/7) | Pinned native executable, six native tests and software Vulkan offscreen oracle passed: marker moved, toolbar unchanged. Linux virtual-display CI added. Physical display timing/hardware acceptance remains open; no CPU readback in windowed path. |
| [#8 Platform triangle](https://github.com/RicardoMilos7/Sprout/issues/8) | Real headless Chrome SwiftShader WebGPU pixel/input checks and WebAudio PCM passed debug/release. Android two-ABI probe APK built/signed, iOS archives emitted; mobile GPU and audio blocked by [carrot#2116](https://github.com/RicardoMilos7/carrot/issues/2116), [carrot#2118](https://github.com/RicardoMilos7/carrot/issues/2118). Device test plan in [platform docs](../spikes/platforms/README.md). |
| [#9 Jolt](https://github.com/RicardoMilos7/Sprout/issues/9) | Linux 4/4 Carrot tests in debug/release; C/C++ ABI 2/2; actual eight-box demo settled. Six target archives checked and both Android SDK executables linked. Browser native ABI blocked by [carrot#2117](https://github.com/RicardoMilos7/carrot/issues/2117); desktop native CI and Apple/device verification outstanding. |

**Carrot pin:** `831b822ad5d169dc7203901125bfe1020b076fd0` ([receipt](../toolchain/carrot.json)). Work is committed directly to `main` by the owner's instruction; no force pushes. See [M0 tracker #1](https://github.com/RicardoMilos7/Sprout/issues/1), [blocked work](blocked.md) and [friction log](friction-log.md). M0 stays open pending verification or a documented plan for each incomplete gate.

## M1 — runtime foundation (unblocked work underway)

- [#11 Core](https://github.com/RicardoMilos7/Sprout/issues/11): completed bounded generational handles, typed frame arena, variable/fixed clocks. 12 tests in both profiles; setup-only vs setup+10k churn = 2 allocations / 80 bytes each, so steady-state churn adds none.
- [#12 Math](https://github.com/RicardoMilos7/Sprout/issues/12): right-handed 2D/3D affine math, five Debug/Release downstream tests and runnable locked point demo; zero measured allocations.
- [#13 Jobs](https://github.com/RicardoMilos7/Sprout/issues/13): typed persistent work-stealing batches and browser serial fallback, 11 native tests in both profiles. Preliminary same-output heavy workload 1.91× faster vs serial; tiny jobs are slower. Native queue allocator/sanitizer work ongoing; [carrot#2125](https://github.com/RicardoMilos7/carrot/issues/2125) and [carrot#2126](https://github.com/RicardoMilos7/carrot/issues/2126) documented.
- [#14 Storage](https://github.com/RicardoMilos7/Sprout/issues/14) / [#15 Queries](https://github.com/RicardoMilos7/Sprout/issues/15): typed archetypes, sparse sets, generations/stable IDs, model/property and exact-drop tests, typed dense/sparse joins and access declarations. Linux release **100,000 3D entities over 201 frames: p50 0.469 ms, p99 0.706 ms; worst 1.388 ms**, 32-frame allocation proof zero after setup. See [ECS benchmark](../packages/ecs/bench/README.md) for controlled baseline. This is not yet a full game-frame or scheduler benchmark.
- [#16 Scheduler](https://github.com/RicardoMilos7/Sprout/issues/16): access graph, ordering sets, cycle diagnostics, deterministic phase execution on persistent jobs, owner-thread publication; stress/sanitizer qualification ongoing. [#17 Changes/hierarchy](https://github.com/RicardoMilos7/Sprout/issues/17): iterative generational tree, 6,000-depth test; journals/deferred buffers/observers in progress.
- [#18 App](https://github.com/RicardoMilos7/Sprout/issues/18): headless plugins and fixed/variable state lifecycle wired to actual typed schedule; deterministic replay example.
- [#19 Reflection](https://github.com/RicardoMilos7/Sprout/issues/19): package annotation/derive, stable schema IDs, migration, strict bounded JSON, unit-enum choices, validated locked native/browser demo; component command integration ongoing.
- [#20 Commands](https://github.com/RicardoMilos7/Sprout/issues/20): deterministic typed scene edit API, undo/redo and bounded canonical snapshots. [#21 CLI](https://github.com/RicardoMilos7/Sprout/issues/21) integration underway.
- [M1 tracker #10](https://github.com/RicardoMilos7/Sprout/issues/10): ECS budget demonstrated on reference CPU; full scheduler stress/sanitizers and zero-allocation native dispatch remain open. No playable engine claim.

## Evidence conventions

Report the precise commands, compiler identity and target, debug/release profile, test totals, and any unverified platforms. Keep measurements separate from performance goals.
