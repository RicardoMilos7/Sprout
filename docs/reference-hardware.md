# Reference hardware

The budgets of [ENGINE.md §14](../ENGINE.md) for games are measured on this PC:

| Property | Reference PC |
| --- | --- |
| CPU | AMD Ryzen 7 5800X3D, 8 cores, 16 threads |
| RAM | 32 GB |
| Graphics | AMD Radeon RX 7800 XT, driver 32.0.32031.5009, DirectX 12 |
| Display | 165 Hz, 125% scale |
| OS | Windows 11 Pro 26300 |

It is somebody's desktop, not a laboratory: other programs run on it, and each result says
what else was busy. Results: [all budgets, and Godot and Bevy](performance.md), [100,000 sprites](../games/sprites-demo/README.md),
[physics](../games/physics-bench/README.md), [a small 3D game](../games/fern-terrace/README.md#frame-times), [the viewport](../spikes/viewport/README.md),
[100,000 entities](../packages/ecs/bench/README.md).

## Build times

The rest of this page is about a server that measured how long builds take.

Recorded before collecting the M0 build-time sample.

| Property | M0 compile reference |
| --- | --- |
| CPU | AMD EPYC 9V74, x86-64 VM, 9 logical CPUs available |
| RAM visible to process | 10,206,448 KiB (9.73 GiB) |
| OS | Debian GNU/Linux 13 (trixie), Linux 6.18.64 |
| Carrot | 0.12.1 dev, commit `831b822ad5d169dc7203901125bfe1020b076fd0`, debug-built driver, LLVM 23.1.8 |
| Workload | Release build of the synthetic fixed-clock example in `sprout_core` |

This is a compiler-workload reference, not a graphics, device, game or real-time
reference. Do not compare its numbers against a hosted CI runner or use them
as evidence of GPU or editor performance. A future benchmark on another host
must establish its own baseline there.

## Initial build-time measurement

21 release builds, each followed by a no-change rebuild on the same host;
one compiler job, using the debug-built pinned driver. Every pair starts with
an empty project target directory; one unmeasured pair first primes the shared
library/source caches and filesystem cache. Each output binary is run and
checked, **outside** the timed interval. No OS disk caches were flushed.

| Build class | Median | p99 (nearest rank) |
| --- | ---: | ---: |
| Empty project target, warmed dependency caches | 497.88 ms | 1,053.43 ms |
| Unchanged project, same target directory | 52.11 ms | 80.42 ms |

[All 21 pairs and compiler receipt](../benches/baselines/m0-build-linux.json).
At this sample size p99 is the slowest sample, not a tail-latency guarantee. The
host is virtualized and shared. This is neither a fresh compiler install nor
an edit-to-running-code hot-reload result. For those budgets the workload must
include compilation, transfer, state migration and the next running frame.

From the root (Python 3.11+):

```sh
python3 benches/build_time.py --machine-id YOUR-MACHINE-ID --out .sprout/build.json
python3 benches/build_time.py --machine-id YOUR-MACHINE-ID --out .sprout/next.json --baseline .sprout/build.json
```

Choose a **unique, nonsecret machine identifier**, not just an OS or CPU model.
The second command rejects changes of identity, OS/kernel, compiler, workload
or sample count. It fails on more than a 10% regression in either median or
p99. A hosted runner cannot be compared to `sprout-m0-linux-01`; hosted CI
instead compares the before and after workload on the same job instance.

## M2 graphics diagnostic profile

The reference VM is Debian 13 on AMD EPYC 9V74, nine available logical CPUs. Pinned Carrot `831b822ad5d1`, wgpu-native v29.0.1.1 and Mesa lavapipe 25.0.7 (LLVM 19.1.7), Vulkan **software** adapter, `LP_NUM_THREADS=4`. Offscreen RGBA8 drawable 1920×1080; a 400×250 grid of 100,000 distinct visible 4px-square sprites; 12 warmup and 100 measured queue-completion-fenced frames. Record p50/p99, worst frame, draw counts and allocation observations. This measures software GPU/API behavior, not physical hardware 60 FPS or displayed scanout. No claim that this VM is a hardware reference; run the same scene on a documented real GPU for the gate.
