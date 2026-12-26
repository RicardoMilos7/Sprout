# Sprout development progress

The roadmap and acceptance gates are in [ENGINE.md](../ENGINE.md). Start each session by checking [blocked work](blocked.md) and the [friction log](friction-log.md). Only tested features count as implemented; a closed issue is not a substitute for its gate.

## M0 — bootstrap (in progress)

| Task | Evidence / remaining gate |
| --- | --- |
| [#2 Workspace & pin](https://github.com/RicardoMilos7/Sprout/issues/2) | Done: verified Carrot 0.12.1 dev (`831b822ad5d1`, LLVM 23.1.8 on x86-64 Linux); edition-2027 workspace; public clock example. |
| [#3 Roadmap/milestones](https://github.com/RicardoMilos7/Sprout/issues/3) | Tracking issues in progress. Native GitHub milestone objects require an authenticated creation interface not available through the current connection; parent issues preserve exact gate/dependency order meanwhile. |
| [#4 CI](https://github.com/RicardoMilos7/Sprout/issues/4) | Desktop Linux, Windows, Apple Silicon macOS; debug/release, supported sanitizers, unsafe inventory, paired benchmarks; dedicated reload and browser jobs. Hosted results pending. |
| [#5 Build baseline](https://github.com/RicardoMilos7/Sprout/issues/5) | Done: 21 paired builds, empty target median/p99 497.88/1053.43 ms, no-change 52.11/80.42 ms. See [raw baseline](../benches/baselines/m0-build-linux.json) and [host receipt](reference-hardware.md). |
| [#6 Reload](https://github.com/RicardoMilos7/Sprout/issues/6) | Linux 1,000 debug and 10,000 release real image swaps, flat measured memory and sole image maps; seven rejected replacement probes preserved the active game. Other native OS runs pending CI. |
| [#7 Viewport](https://github.com/RicardoMilos7/Sprout/issues/7) | GPU compositor and Radish pane implementation; tests/verification ongoing. Physical display timing, resize and hardware acceptance unverified; no CPU readback in windowed path. |
| [#8 Platform triangle](https://github.com/RicardoMilos7/Sprout/issues/8) | Real headless Chrome SwiftShader WebGPU pixel/input checks and WebAudio PCM passed debug/release. Android two-ABI probe APK built/signed, iOS archives emitted; mobile GPU and audio blocked by [carrot#2116](https://github.com/RicardoMilos7/carrot/issues/2116), [carrot#2118](https://github.com/RicardoMilos7/carrot/issues/2118). Device test plan in [platform docs](../spikes/platforms/README.md). |
| [#9 Jolt](https://github.com/RicardoMilos7/Sprout/issues/9) | Linux 4/4 Carrot tests in debug/release; C/C++ ABI 2/2; actual eight-box demo settled. Six target archives checked and both Android SDK executables linked. Browser native ABI blocked by [carrot#2117](https://github.com/RicardoMilos7/carrot/issues/2117); desktop native CI and Apple/device verification outstanding. |

**Carrot pin:** `831b822ad5d169dc7203901125bfe1020b076fd0` ([receipt](../toolchain/carrot.json)). Work is committed directly to `main` by the owner's instruction; no force pushes. See [M0 tracker #1](https://github.com/RicardoMilos7/Sprout/issues/1), [blocked work](blocked.md) and [friction log](friction-log.md). M0 stays open pending verification or a documented plan for each incomplete gate.

## M1 — runtime foundation (unblocked work underway)

- [#11 Core](https://github.com/RicardoMilos7/Sprout/issues/11): bounded generational handles/slot pool, typed frame arena, variable/fixed clocks underway; initial 12 native unit tests passed.
- [#12 Math](https://github.com/RicardoMilos7/Sprout/issues/12), [#13 Jobs](https://github.com/RicardoMilos7/Sprout/issues/13), [#14 ECS storage](https://github.com/RicardoMilos7/Sprout/issues/14) and [#15 access/query API](https://github.com/RicardoMilos7/Sprout/issues/15) are being developed/tested in parallel while M0 native checks and upstream blockers remain open.
- [M1 tracker #10](https://github.com/RicardoMilos7/Sprout/issues/10) requires a measured <2 ms/100k entity update and sanitizer-clean scheduling; neither has yet been established. Separate public run/demos from future targets. Do not advertise a playable engine yet.

## Evidence conventions

Report the precise commands, compiler identity and target, debug/release profile, test totals, and any unverified platforms. Keep measurements separate from performance goals.
