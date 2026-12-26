# Sprout roadmap

[ENGINE.md](../ENGINE.md#15-milestones) defines the gates, dependencies, and definition of done. GitHub issues track deliverables; a ticket or prototype is not a passed gate. See [the progress log](progress.md) for what has actually run.

Work in this order:

```text
M0 → M1 → M2 → M3 → M4 → M5 → M6 → M7 → M8 → M14
   → M9 → M10 → M11 → M12 → M13 → M15 → M16 → M17 → M18 → M19
```

M14 deliberately follows M8: verify world/asset streaming and eviction on a real traversal **before** building content-heavy features. Within a milestone, each issue has prerequisites and acceptance criteria. Leave an unpassed gate open; when an upstream limitation blocks work, link its reproduction and exit plan rather than marking it done.

Stage A has two independently blocked subdeliverables: [#96 authored glTF
vertex and material import](https://github.com/RicardoMilos7/Sprout/issues/96)
([Carrot #2129](https://github.com/RicardoMilos7/carrot/issues/2129)) and
[#97 float HDR intermediate](https://github.com/RicardoMilos7/Sprout/issues/97)
([Carrot #2130](https://github.com/RicardoMilos7/carrot/issues/2130)).
Existing LDR/material paths and other unblocked rendering work continue.


## M0: start here

[M0 gate: workspace and feasibility](https://github.com/RicardoMilos7/Sprout/issues/1). A spike needs a real run or a linked issue with a plan. Cross-builds, emulators, mocks and physical runs are separate kinds of evidence.

| Foundation | Four spikes |
| --- | --- |
| [Workspace and toolchain pin (#2)](https://github.com/RicardoMilos7/Sprout/issues/2) | [1,000 safe script reloads per desktop (#6)](https://github.com/RicardoMilos7/Sprout/issues/6) |
| [Development tracker and native milestones (#3)](https://github.com/RicardoMilos7/Sprout/issues/3) | [A zero-readback Radish GPU viewport (#7)](https://github.com/RicardoMilos7/Sprout/issues/7) |
| [Desktop debug/release CI (#4)](https://github.com/RicardoMilos7/Sprout/issues/4) | [Web/Android/iOS triangle, input and sound (#8)](https://github.com/RicardoMilos7/Sprout/issues/8) |
| [Build and iteration times (#5)](https://github.com/RicardoMilos7/Sprout/issues/5) | [Carrot-driven Jolt falling boxes (#9)](https://github.com/RicardoMilos7/Sprout/issues/9) |

The `[M…] Gate:` links are **tracking issues**, not GitHub milestone objects. Assign them and their children to the corresponding GitHub milestones when those objects are available; keep [#3](https://github.com/RicardoMilos7/Sprout/issues/3) open until that is done. Reuse existing issues instead of recreating them.

## M1: what can run in parallel?

[M1 gate (#10)](https://github.com/RicardoMilos7/Sprout/issues/10) contains the detailed tasks. The dependency links, not issue-number order, determine what unblocks what:

- Start [core/handles (#11)](https://github.com/RicardoMilos7/Sprout/issues/11) and [math (#12)](https://github.com/RicardoMilos7/Sprout/issues/12) independently. Stable world identities must outlive a cell unloading; live runtime handles must still reject stale generations.
- Given core, build [persistent jobs (#13)](https://github.com/RicardoMilos7/Sprout/issues/13) and [ECS storage (#14)](https://github.com/RicardoMilos7/Sprout/issues/14) independently. [Query/access declarations (#15)](https://github.com/RicardoMilos7/Sprout/issues/15) make [scheduler conflict checks (#16)](https://github.com/RicardoMilos7/Sprout/issues/16) possible.
- [Deferred changes and hierarchy (#17)](https://github.com/RicardoMilos7/Sprout/issues/17) and [reflection (#19)](https://github.com/RicardoMilos7/Sprout/issues/19) feed [shared commands (#20)](https://github.com/RicardoMilos7/Sprout/issues/20). [Application states and plugins (#18)](https://github.com/RicardoMilos7/Sprout/issues/18) then give the [CLI (#21)](https://github.com/RicardoMilos7/Sprout/issues/21) something real to run.
- Finish with [the reference benchmark and sanitizer stress test (#22)](https://github.com/RicardoMilos7/Sprout/issues/22). A working API by itself does not prove that moving 100,000 entities takes less than 2 ms or that the parallel schedule is race-free.

## Milestones in execution order

Open a gate to see its deliverables, their dependencies and their individual acceptance tests. The numbers below are live issue links, not completion scores.

| Gate | Deliverables | What must be demonstrated |
| --- | ---: | --- |
| [M0 · Workspace and four feasibility spikes (#1)](https://github.com/RicardoMilos7/Sprout/issues/1) | 8 | Each spike passes or has a linked blocker and plan. |
| [M1 · Core runtime, ECS and command layer (#10)](https://github.com/RicardoMilos7/Sprout/issues/10) | 12 | Move 100,000 entities in <2 ms; scheduler sanitizer stress is clean. |
| [M2 · Window, input, 2D rendering and assets (#23)](https://github.com/RicardoMilos7/Sprout/issues/23) | 5 | Play Pong; draw 100,000 sprites at 60 FPS. |
| [M3 · 2D physics, mixer and game UI (#29)](https://github.com/RicardoMilos7/Sprout/issues/29) | 4 | Play a platformer built only on public APIs. |
| [M4 · Scripting and hot reload (#34)](https://github.com/RicardoMilos7/Sprout/issues/34) | 2 | Edit a running platformer without losing state. |
| [M5 · Editor v1, 2D tools and remote API (#37)](https://github.com/RicardoMilos7/Sprout/issues/37) | 3 | Build the same level with the editor and with commands only. |
| [M6 · 3D stage A, physics and tools (#41)](https://github.com/RicardoMilos7/Sprout/issues/41) | 3 | Play a third-person 3D demo. |
| [M7 · Animation, navigation and authoring (#45)](https://github.com/RicardoMilos7/Sprout/issues/45) | 3 | Animated enemies pathfind through the demo. |
| [M8 · Stage-B renderer and optimization (#49)](https://github.com/RicardoMilos7/Sprout/issues/49) | 2 | Meet §14 budgets and publish matched measurements. |
| [M14 · World and asset streaming, budgets and LOD (#52)](https://github.com/RicardoMilos7/Sprout/issues/52) | 4 | Cross a large world without hitches or exceeding budgets. |
| [M9 · Networking (#57)](https://github.com/RicardoMilos7/Sprout/issues/57) | 1 | Two players remain playable with 150 ms latency and 5% loss. |
| [M10 · Web/mobile export (#59)](https://github.com/RicardoMilos7/Sprout/issues/59) | 2 | Run exported games in a browser, on Android and on iOS. |
| [M11 · Version control, sequencer, graphs and debugging (#62)](https://github.com/RicardoMilos7/Sprout/issues/62) | 4 | Ship a cutscene and a seeded generated level. |
| [M12 · Accessibility, templates, crash reports and telemetry (#67)](https://github.com/RicardoMilos7/Sprout/issues/67) | 4 | Build every template; send nothing before consent. |
| [M13 · Optional ray tracing and temporal upscaling (#72)](https://github.com/RicardoMilos7/Sprout/issues/72) | 2 | Keep raster working; measure quality and latency. |
| [M15 · Virtualized geometry, GI and anti-aliasing (#75)](https://github.com/RicardoMilos7/Sprout/issues/75) | 3 | Measure quality and cost against reference scenes. |
| [M16 · Effects, characters, world sim and adaptive audio (#79)](https://github.com/RicardoMilos7/Sprout/issues/79) | 4 | Run a combined showcase within frame and memory budgets. |
| [M17 · Advanced AI, vehicles and ragdolls (#84)](https://github.com/RicardoMilos7/Sprout/issues/84) | 3 | Play a level with squads, a crowd and drivable vehicles. |
| [M18 · Distributed builds and automated playtesting (#88)](https://github.com/RicardoMilos7/Sprout/issues/88) | 2 | Demonstrate a faster cached rebuild and nightly bot replays. |
| [M19 · Localization, signed patching and DLC (#91)](https://github.com/RicardoMilos7/Sprout/issues/91) | 4 | Ship a delta patch and a content pack in a second language. |

**Before publishing 1.0:** confirm the [newcomer and agent acceptance test](https://github.com/RicardoMilos7/Sprout/issues/95) passes, required targets have actual run evidence, all budgets are reported, and known limitations are documented.
