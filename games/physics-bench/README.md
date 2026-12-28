# 5,000 bodies in 2D, 1,000 in 3D

**Both budgets are met on a desktop PC** (60 FPS, [ENGINE.md §14](../../ENGINE.md)). Ryzen 7 5800X3D,
Windows 11, Carrot 0.13.2 release, December 28, 2026; a browser and a recorder used 2–5 of the 16
logical processors. Every frame steps Jolt, reads all bodies and reads all contacts; nothing may sleep.

| Scene | Workers | Median | p99 | Worst | Over 16.7 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2D, 5,000 bodies, 11,911 contacts, `parallel8 tuned`, two runs | 8 | 7.5 / 7.6 ms | 8.5 / 8.9 ms | 8.6 / 9.1 ms | 0 of 402 |
| 2D, the same, `parallel tuned` | 4 | 10.4 ms | 11.8 ms | 11.9 ms | 0 of 201 |
| 2D, the same, no option | none | 29.8 ms | 35.5 ms | 37.4 ms | 201 of 201 |
| 3D, 1,000 boxes, balls and capsules, 2,493 contacts, `3d`, three runs | 8 | 1.6–1.7 ms | 2.0–2.2 ms | 3.6 ms | 0 of 1,800 |
| 3D, the same | 4 | 1.9–2.2 ms | 2.4–2.8 ms | 3.4 ms | 0 of 1,800 |
| 3D, the same | none | 4.3–5.4 ms | 5.7–7.3 ms | 8.7 ms | 0 of 1,800 |

So 5,000 bodies in 2D need the engine's workers. `carrot run games/physics-bench --release -- 3d`
also checks that every body ends at the same position with 0, 4 and 8 workers. Older measurements,
on a shared server, follow.

## The 2D scene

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
nor does it include the lock-callback allocations Carrot made at that pin.
Trace mode was disabled for these timings.

## Sharded contact cache / native ABI diagnostic

The contact queue now uses sixteen preallocated tables and disjoint atomic
output reservations, retaining only the handles/sensor flag required for End
callbacks. It cannot grow during an update and reports either shard or output
capacity exhaustion as incomplete. The same 5,000-body reference scene is also
available as an opt-in C++ ABI diagnostic, independently of Carrot worker costs:

```sh
cmake --build <physics-build-dir> --config Release --target sprout_physics2d_bench
<path-to-sprout_physics2d_bench> 4
```

This harness creates its three pump threads once (coordinator + 3 pumps) and
uses the same native begin/worker/end protocol as Sprout's real executor. It
is **not** a substitute for the Carrot game benchmark. On the shared Linux VM,
with the same compiler, archive, inputs and 201 measured samples, two successive
baseline/candidate pairs yielded:

| Pair | Baseline full-frame p50 / p99 | Sharded full-frame p50 / p99 | Baseline → sharded missed frames |
| --- | ---: | ---: | ---: |
| 1 | 50.191 / 128.909 ms | 31.501 / 295.107 ms | 201 → 163 |
| 2 | 31.952 / 100.331 ms | 23.249 / 158.271 ms | 201 → 195 |

Every run retained 5,000 active bodies, exactly 11,911 peak contacts, zero
out-of-plane coordinates, identical final-state byte hash
`e590cd4d05dbc1b2` and 403 Jolt allocation requests for 20,132,768 bytes.
The median improved in both pairs, but tail latency did not; other builds were
running on the VM. The sharded map removes global callback serialization and
reduces contact-cache record size, but **neither 60 FPS nor zero native
allocations has been demonstrated**. Isolated Carrot and native p99 runs are
still needed before claiming a frame-budget win.

## Explicit solver capacity budgets

Use `tuned` as an optional final argument to select 131,072 body pairs,
32,768 contact constraints and an 8 MiB *initial* scratch reserve. The
standard mode remains conservative; the explicit tuning does not silently
trade correctness for speed. Both modes validate all states, events, active
bodies and actual Jolt update errors throughout the exact same workload:

```sh
carrot run games/physics-bench --release -- parallel tuned
carrot run games/physics-bench --release -- parallel8 tuned
sprout_physics2d_bench 4 tuned
```

Carrot pin `857d02a0e024`, Jolt 5.3.0, shared Linux x86-64 VM: actual
persistent Sprout workers, same executable, 180 warmup + 201 measured
frames in each mode. Native diagnostic uses the same scene and ABI with
persistent C++ test pumps; it also checks the final-state byte hash.
Peak RSS is Linux child process `getrusage(RUSAGE_CHILDREN).ru_maxrss` from
separate Python subprocess invocations, not requested allocation bytes.

| Four workers | Conservative default | Explicit tuned | Change |
| --- | ---: | ---: | ---: |
| Carrot step + readback p50 | 23.154 ms | 19.149 ms | -17.3% |
| Carrot step + readback p99 | 163.940 ms | 81.022 ms | -50.6% |
| Carrot peak RSS | 74,288 KiB | 42,736 KiB | -42.5% |
| Carrot missed 16.67 ms frames | 165/201 | 162/201 | -3 frames |
| Native ABI step + readback p50 | 38.971 ms | 28.733 ms | -26.3% |
| Native ABI step + readback p99 | 210.019 ms | 117.055 ms | -44.3% |
| Native ABI peak RSS | 73,468 KiB | 42,112 KiB | -42.7% |
| Warm scratch reserve | 120 MiB | 28 MiB | -76.7% |
| Bridge contact-buffer capacity | 40 MiB | 12 MiB | -70.0% |

Every run retained 5,000 active bodies, exactly 11,911 peak contacts, zero
out-of-plane coordinates and 403 Jolt allocation requests for 20,132,768
bytes. The native ABI final-state hash was identical (`e590cd4d05dbc1b2`).
The memory reduction is a demonstrated configuration improvement with
observable Jolt solver failures when the chosen limits are exceeded (the
regression test deliberately overlaps 100 bodies at low limits). Shared-host
latency varies substantially. These timings do not qualify a 16.67 ms p99
budget; use isolated hardware and production scenes to choose capacities.

Eight persistent Sprout workers with tuned capacity in another shared-host
run: step + readback p50 **17.183 ms**, p99 **48.977 ms**, worst 150.123 ms;
113/201 misses, RSS 43,248 KiB, same 5,000 active / 11,911 peak contacts /
zero Z / 403 requests and 20,132,768 bytes. This is closer to the frame
target, but still does not satisfy it.

### Why allocation requests remain: actual Jolt call sites

An opt-in Linux-only GCC/Clang diagnostic records allocation return PCs in
fixed storage. Never use its latency for A/B timing: the trace adds a mutex
and address recording on each Jolt allocation. The default CMake build has
no callsite recording. To reproduce using the pinned archive:

```sh
cmake -S packages/physics -B build/jolt-sites -DCMAKE_BUILD_TYPE=Release \
  -DSPROUT_JOLT_ALLOC_SITES=ON
cmake --build build/jolt-sites --target sprout_physics2d_bench --parallel 2
build/jolt-sites/sprout_physics2d_bench 4 tuned > alloc-sites.log 2>&1
# Resolve each 0x... address in the final ALLOC_SITE_INTERVAL block:
addr2line -Cfe build/jolt-sites/sprout_physics2d_bench <address>
```

The native benchmark is linked non-PIE only in this diagnostic build so the
addresses resolve against that executable. An `untracked` nonzero count
means the fixed trace table exhausted its capacity; do not claim complete
attribution in that case. The first interval contains setup/warmup; the
second covers exactly the 201 sampled frames.

A return-PC instrumentation run on the same tuned 5,000-body scene resolved
all 403 / 20,132,768 B successful requests to pinned Jolt's broadphase tree:

| Actual native allocation site | Requests | Requested bytes |
| --- | ---: | ---: |
| `JPH::QuadTree::UpdatePrepare` | 201 | 4,020,000 |
| `JPH::QuadTree::BuildTree` | 201 | 16,080,000 |
| `JPH::QuadTree::BuildTree` (growth) | 1 | 32,768 |

The pinned [QuadTree.cpp](https://github.com/jrouwe/JoltPhysics/blob/0373ec0dd762e4bc2f6acdb08371ee84fa23c6db/Jolt/Physics/Collision/BroadPhase/QuadTree.cpp)
allocates temporary node-ID and center arrays per tree rebuild. These are
upstream allocations, not Sprout's contact buffers or adaptive temp arena.
Removing them would require a separately qualified Jolt allocator/reuse
policy or upstream change, and must preserve Jolt's alignment/ownership
contracts. Current stats correctly continue to count every request.

### Native dependency enqueue batching

Jolt can release several ready dependency jobs in one callback. The bridge
now publishes the fitting group under one queue mutex acquisition, not one
lock per job, and notifies pumps only after unlocking. Saturation keeps the
same retained-reference/execute fallback. Two paired tuned eight-worker
native ABI runs (second pair reversed, same 5k-body oracle) measured
step+readback p50 23.106→19.019 ms and 32.361→23.312 ms. p99 was mixed,
62.360→88.143 ms and 92.509→68.889 ms; missed frames 164→116 and 199→167.
Every run had the exact same final byte hash, active/contact counts, planar
invariant and allocation totals. This is measured reduction in median
queue/solver overhead on shared-host runs, not a demonstrated tail-latency
or 60 FPS gate pass.

### Bulk level loading: real public API batch spawn

```sh
carrot run games/physics-bench --release -- spawn
```

This mode repeats 17 pairs, alternating individual primitive spawning and
`World2D.spawn_batch`, with identical prebuilt 5,000 descriptors, tuned
native capacities, same ground and first serial 60-Hz Jolt step. It verifies
all ordered first-step body positions, orientation, linear/angular
velocities, off-plane values and activation/sensor invariants against the
first reference run. Descriptor/source preparation and state readback are
outside the timers; output and raw-layout conversion are included. Initial
world construction/floor spawn are also identical and excluded.

Observed Linux native actual Carrot API / pinned Jolt:

| Median of 17 alternating pairs | Individual spawn | Native Jolt bulk spawn | |
| --- | ---: | ---: | ---: |
| Spawn only | 2.751 ms | 3.036 ms | 10.4% slower |
| Spawn + first fixed solver step | 130.803 ms | 4.670 ms | **28.0× faster** |

Every first-step state matched exactly. Jolt's actual
`AddBodiesPrepare`/`AddBodiesFinalize` avoids the deep incrementally built
broadphase that the single-body path has to repair in its first Update.
This is a demonstrated **level startup** improvement, not a steady-state
frame budget pass. A scene starting with dense contacts/constraints can
have different first-step costs and needs its own solver limits/oracle.

A second independent 17-pair run reproduced the result: spawn only
2.694→2.968 ms, spawn + first step **126.708→4.527 ms (28.0×)**, again
with exact first-step state and active/sensor checks. The benchmark reports
host-specific timings; the semantic oracle is independent of timing.
