# Crossing gate: from cell leases to real services

A repeatable native integration test, not a model or a rendering/IO benchmark.
64 persistent garden actors occupy sectors near (+1,000,000, −1,000,000).
A fixed-seed path crosses 50-metre cells with 150 m/s prediction, teleports
20,000 cells away and returns. Checks run during every step, then every actor
is explicitly unregistered. One ordered lease acquires a **Jolt 2D body**,
an A* route on the real **navigation mesh**, **AI scheduler** membership and
a looped voice mixed to a real **offline stereo PCM buffer**. An acquisition
failure rolls back already created resources. The run steps Jolt, checks a
retired generation-qualified handle after it is reused, verifies active AI
IDs always resolve to an owned route and live body, verifies the mix is
silent whenever the registry is empty, and replays occasional acknowledged
events to reject double execution. No physical audio output is required.

## Reproduce

From the checkout with the pinned compiler, build the Jolt library as for other
native engine examples. On Linux:

```sh
python3 packages/physics/verify.py --build-dir /tmp/sprout-crossing-jolt --build-only
export LIBRARY_PATH="/tmp/sprout-crossing-jolt/stage/lib${LIBRARY_PATH:+:$LIBRARY_PATH}"
carrot build spikes/world-services --locked --release -o /tmp/world-services
python3 spikes/world-services/check.py /tmp/world-services --rounds 9 --out /tmp/crossing.json
```

Add `--cpu N` to pin to an available logical CPU, or `--max-worst-ms N` on
a controlled reference machine to make a local frame threshold fail while
preserving raw results. The native executable also runs without Python and
checks the same behavioral receipts. Desktop Release CI runs it; Linux also
uploads raw frame times and process high-water RSS.

## Measured native gate

Linux x86-64, pinned Carrot `9a1bbdf13357`, LLVM 23.1.9, Jolt 5.3.0,
9 independently launched Release processes pinned to logical CPU 8. Each
completed 64 warmup + 2,048 measured frames and 33 teleports, 1,941 service
acquisitions and exactly 1,941 releases, peak 12 whole attachments/108 tracked
cells, 5,742 AI visits, 198 completely silent frames, and receipt
`2693746476435094079`. All native handles, agent registrations and voices
were retired on teardown. Across **18,432 measurements**, p50/p99/p99.9/worst
were **0.006309/0.030446/0.501348/2.466210 ms**; **0** exceeded 16.67 ms.
Maximum process RSS was **13,440 KiB**, including native startup, Jolt and
the diagnostic buffers. This is a fixed fixture and capacity bound, not a
memory bound for arbitrary content or evidence of GPU/display time.

[Raw frame times, binary ID and per-process memory](linux-crossing.json).
The interval includes streaming, service acquisition/retirement, AI/route
lookups, Jolt stepping and offline audio mixing; structural invariant scans and
printing are outside. Physical hardware, presentation, disk/network IO and
mobile thermal behavior are not inferred.

## Distance-work gate

`carrot run spikes/world-services --example service_lod --locked --release`
runs 96 actors through 384 fixed ticks of a camera sweep. It samples a real
sprite clip, refreshes Jolt body poses, updates real AI priorities, and
repositions looping spatial voices. All builds execute **384 authoritative
physics steps and 307,200 stereo PCM frames** in every profile, including
four 200-sample mix callbacks per game tick. These are counts of real optional
operations, **not an inferred frame-time improvement**.

| Profile | Animation | Physics proxy refresh | AI reconsideration | Voice position |
|---|---:|---:|---:|---:|
| Every frame | 36,864 | 36,864 | 36,864 | 36,864 |
| Desktop high | 24,663 | 24,514 | 24,515 | 24,513 |
| Web | 15,985 | 13,986 | 13,987 | 12,027 |
| Mobile | 13,640 | 10,857 | 10,856 | 9,048 |

Pinned native Linux Release. Web/mobile here are **quality presets**, not tests
on browsers or phones. A native unit regression checks each per-tick cap,
non-starvation, resumption elapsed time, and zero fresh heap allocations over
256 warmed 96-actor planning passes.

## M14 full streamed-world/render crossing

The same native seeded test can run physics, navigation, AI, audio, cell
handoff **and actual GPU rendering in the same measured frame**. 64 terrain
cells share two meshes cooked from a real heightfield. Residency controls
submission: unloaded/prefetch-only cells do not draw, proxy cells use the
coarse mesh, and loaded cells select from actual camera projection and
per-instance history. Both lenses cross mixed-resolution boundaries; the
renderer reads back its offscreen 96×96 color attachment and requires terrain
pixels on visible frames and a genuine clear when the world has unloaded.
Before drawing, absolute sectors are differenced in integer space.
The comparison forces the full mesh for the same cells on exactly the same
route. It changes geometric detail, **not** visibility, gameplay, or
which events are consumed. It is not a pixel-identical rendering A/B.

```sh
# Use the same Jolt/locked build setup shown above and a real supported GPU provider.
python3 spikes/world-services/check.py /tmp/world-services \
  --compare-lod --rounds 3 --out /tmp/m14-world.json
```

Pinned native Linux x86-64, software Vulkan (Mesa llvmpipe LLVM 19.1.7),
CPU 8, three interleaved pairs. Each process: 64 warmup + 2,048 measured
frames, 1,856 visible/192 empty, peak 21 drawn instances. The same 1,941
service attachments/retirements and gameplay digest passed in every lane.
LOD drew **3,846,392 vs 8,270,336 triangles** (53.5% fewer); 5,310
full-detail instances and 10,843 simplified instances. Per-process p50 fell
in **3/3 pairs**, median paired reduction **41.5%**. Aggregate results below;
near/far bins are alternating low/high camera passes, including blank
teleport frames in both groups.

| Full frame including readback | All fine | LOD |
|---|---:|---:|
| Near/far p50 (ms) | 1.945 / 2.276 | 1.872 / 0.799 |
| Overall p50 / p99 (ms) | 1.996 / 5.675 | 1.156 / 3.026 |
| p99.9 / worst (ms) | 26.243 / 67.066 | 7.602 / 61.952 |
| Above 16.667 ms | 7 / 6,144 | 3 / 6,144 |
| Peak process RSS (KiB, includes driver) | 134,300 | 101,040 |

[Raw samples, adapter, per-process memory and build identity](linux-gpu-crossing.json).
Three LOD frames still missed 60 Hz. This is a published reference gate, not a
hitch-free claim, physical input-to-display latency result, or a Metal, DX12
or mobile-hardware result. Meshes are shared and resident; neither lane reads
from disk. Hosted Vulkan correctness checks also retain their raw timings;
enforce a chosen worst-frame threshold with `--max-worst-ms` only on a
controlled reference device.
