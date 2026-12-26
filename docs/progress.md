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

## M1 verification follow-ups

- The final scheduler stress suite passed 15/15 each in Debug, Release, actual ASan+UBSan (local LSan disabled due host ptrace), and TSan. Inline dispatch: exactly 16 requests/529 bytes for 1 and 1,000 frames. Native packetized work stealing still allocates in std synchronization, so M1 remains open under [carrot#2125](https://github.com/RicardoMilos7/carrot/issues/2125), not a green full-frame claim. Native jobs 12/12 tested and small-wave two-worker concurrency regression fixed. The final heavy-job example had 14.024 ms serial vs 8.285 ms four-worker median on one shared Linux host; tiny jobs are faster inline.
- ECS after hierarchy/events work: 19/19 Linux Debug/Release, actual ASan+UBSan and browser-Wasm Release; same-host benchmark p50/p99 0.381/0.668 ms. Full app replay: 8/8 tests, 10,000 scheduled frames add zero heap calls/bytes. Browser serial implementations tested with actual Wasm/Node.
- CLI/scene commands: 17/17 native Debug/Release; actual executable install, scaffold, build, run, test, typed component queries/edits and structured failures passed. `sprout import` and `sprout export` report unsupported until applicable milestones. Scene materialization/capture: 4/4 both profiles, validated fresh ECS world (stable authored IDs retained, stale live handles rejected). See [agent skill](../skills/sprout/SKILL.md).

## M2 — first game and rendering (in progress)

- [#24 Window](https://github.com/RicardoMilos7/Sprout/issues/24): actual public native Window/Device/Surface ownership; resize/minimize/recovery and bounded waits; four lifecycle tests passed both profiles. Complete two-window program linked Linux; cross objects for Windows x64/ARM64 and Apple Silicon. Real Xvfb/native display checks are in CI, hardware checks pending.
- [#25 Input](https://github.com/RicardoMilos7/Sprout/issues/25): bounded rebindable actions, keyboard/mouse/touch/gamepad, deterministic edges/focus/lifecycle. 11/11 native Debug/Release, ASan+UBSan and actual browser Wasm tests; 5,000-event model and zero additional heap allocations over 1,000 warmed frames.
- [#26 Render](https://github.com/RicardoMilos7/Sprout/issues/26): real shared render DAG, leased targets, shader reload rollback, GPU timing query, pixel camera, atlas sprites, tiles and particles. Real software Vulkan exact-pixel checks passed. In same-output 100k distinct visible color-changing sprites, median across three paired trials: prep **3.588→0.442 ms**, completion-fenced p50 **83.106→42.600 ms**, p99 **365.332→219.205 ms**, upload **6.4→0.4 MB/frame**, peak RSS **184,296→121,216 KiB**. See [measurements](../games/sprites-demo/README.md) and [raw trials](../games/sprites-demo/benchmarks/lavapipe-linux.json). This software adapter still misses 16.7ms; physical GPU 60 FPS gate remains open.
- [#27 Assets](https://github.com/RicardoMilos7/Sprout/issues/27): stable sidecars/content hash, bounded import, worker/cache/atomic dependency reload, refcount/pin eviction, verified packs, typed media; optional PNG/WAV/GLB adapters and fixtures under verification. No large generated assets committed.
- [#28 Pong](https://github.com/RicardoMilos7/Sprout/issues/28): complete public-package desktop code with two-player keys, scored 487-tick deterministic golden replay and original palette. Native Debug/Release headless tests, actual browser replay, sanitizer, 10k seeded fuzz inputs, actual installed CLI and real GPU offscreen checks. [Actual frame](../games/pong-desktop/docs/rally-487.png), [run commands](../games/pong-desktop/README.md). Visible window/physical player acceptance not yet established; hosted virtual display smoke configured.

## M3 — unblocked early work while physical gates remain open

- [#30 Physics](https://github.com/RicardoMilos7/Sprout/issues/30): native Jolt 2D production wrapper in progress, based on the verified M0 pin.
- [#31 Audio](https://github.com/RicardoMilos7/Sprout/issues/31): real bounded stereo bus/voice/stream mixer with native callback/refill and offline PCM oracle. Explicit Null backend exercised; physical audible playback pending; real native allocation gate in progress.
- [#32 Game UI](https://github.com/RicardoMilos7/Sprout/issues/32): reusable layout/focus/action layer underway.
- [#33 Platformer](https://github.com/RicardoMilos7/Sprout/issues/33): original Pea Steps map and bounded solid span importer, integrating public physics/audio/UI/renderer; not yet a playable milestone.

## Evidence conventions

Report the precise commands, compiler identity and target, debug/release profile, test totals, and any unverified platforms. Keep measurements separate from performance goals.
