# Sprout roadmap

[ENGINE.md](../ENGINE.md#15-milestones) defines the gates, dependencies, and definition of done. GitHub issues track deliverables; a ticket or prototype is not a passed gate. See [the progress log](progress.md) for what has actually run.

Work in this order:

```text
M0 → M1 → M2 → M3 → M4 → M5 → M6 → M7 → M8 → M14
   → M9 → M10 → M11 → M12 → M13 → M15 → M16 → M17 → M18 → M19
```

M14 deliberately follows M8: verify world/asset streaming and eviction on a real traversal **before** building content-heavy features. Within a milestone, each issue has prerequisites and acceptance criteria. Leave an unpassed gate open; when an upstream limitation blocks work, link its reproduction and exit plan rather than marking it done.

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
