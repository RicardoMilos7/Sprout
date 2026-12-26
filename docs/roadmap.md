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
