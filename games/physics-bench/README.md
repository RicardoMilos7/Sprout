# Native 5,000-body reference scene

Prepare the Jolt archives as documented by `packages/physics/verify.py`.
Then run this workspace member in release:

```sh
carrot run games/physics-bench --release
carrot run games/physics-bench --release -- parallel
carrot run games/physics-bench --release -- parallel8
```

100 × 50 dynamic sphere cross-sections fall under gravity onto a wide floor
in the real plane-locked Jolt system. Sleep is disabled on **all** 5,000
bodies, with every frame checked for finite positions, XY invariance,
complete event queue and minimum active count. The first 180 frames warm
the collision caches; 201 subsequent frames record both Jolt step and
step+batched event/body readback+validation timing. Reports median,
99th-percentile, worst latency, missed 16.67 ms frames and contact counts.
Startup, spawning, buffer reservation, sorting measurements and stdout
are not in the timed sample. This is native physics evidence, not a
renderer/game frame budget or a cross-machine comparison.


## Initial reference measurement (before scratch/engine-job improvements)

Pinned Carrot 0.12.1 dev `831b822ad5d1`, Jolt 5.3.0, Linux x86-64 on the
shared AMD EPYC 9V74 VM (other compiler work running): **5,000 active minimum,
11,911 events peak, max off-plane coordinate exactly 0**. 201 measured frames.
Single-thread Jolt step p50 **82.488 ms**, p99 **401.627 ms**, worst 441.486 ms;
including readback p50 82.984 ms, p99 402.064 ms, worst 441.952 ms. All 201
frames missed 16.67 ms. The budget is **not met**. Instrumented Jolt allocator
requested 25,027,748,768 bytes in 604 successful requests across these frames
(not RSS). Native temporary allocation fallback and serial execution require
optimization; shared-host timing noise also warrants an isolated rerun.


## Adaptive scratch + real engine-worker Jolt dependency jobs

Same pinned compiler, machine, scene, warmup and 201 measured samples, shared
VM load. Four-worker mode uses `PhysicsExecutor` on Sprout's persistent
workers. Timing and allocation diagnostics are separate:

| Native mode | Step p50 | Step p99 | Step + readback p50 | Step + readback p99 | Readback worst | 60 FPS misses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Serial | 69.117 ms | 384.435 ms | 69.744 ms | 385.071 ms | 408.603 ms | 201/201 |
| 4 engine workers | 25.928 ms | 77.820 ms | 26.333 ms | 79.139 ms | 118.843 ms | 201/201 |

Both runs retained all 5,000 active bodies, the same peak 11,911 events,
and max Z of 0. The parallel p50 step+readback is 2.65× faster in these
runs; neither meets the budget. The warmed Jolt allocator observed exactly
403 requests and 20,132,768 requested bytes in each run, down from the
initial 604/25,027,748,768 bytes (~99.92% reduction in requested bytes).
This is allocation traffic, not RSS; it is **not zero native allocations**,
nor does it include Carrot's own mutex/closure allocation limitation
[#2125](https://github.com/RicardoMilos7/carrot/issues/2125). Trace mode was
disabled for these timings.
