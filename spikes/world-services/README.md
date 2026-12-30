# Crossing gate: from cell leases to real services

A repeatable native integration test, not a model. The last section is the same
crossing with [content from disk](#crossing-with-content-from-disk).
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

## Crossing with content from disk

A camera flies at 100 m/s over a world of 320 × 16 cells and jumps twice, 4 km
ahead, to places that were never loaded. Each cell has its own ground mesh
(32,768 triangles), 1024×1024 picture, animation and sound, about 13 MB in
twelve files: three qualities of each kind, read coarse first. The bodies,
routes, AI and voices of the first section run in the same frames.

```sh
python3 spikes/world-services/check_content.py /tmp/world-services \
  --content /tmp/world-content --out /tmp/content.json
```

It makes the files once (64 different cells, 0.8 GB; each cell of the world loads
and pays for its own copy), then flies once with each platform's own
`ResidencyBudget`. `--small` divides all sizes and budgets by 16, for a computer
without a graphics card; hosted Vulkan runs that.

The run stops if:

- textures, meshes, animation or sound ever count more than their budget. Files
  on their way are counted before they are read;
- a file is missing, damaged or never accounted for;
- there is a hole in the ground near the camera. A cell without files draws a
  shared plain tile;
- an actor in the AI schedule has no body or route;
- anything is left when the world is closed.

Windows 11, Ryzen 7 5800X3D, Radeon RX 7800 XT, DirectX 12, 640×360, 1800 frames
in each row. A frame is everything on the game's thread, including the wait for
the graphics card. Frames start 8.3 ms apart, so the disk gets half the time it
would have at 60 pictures a second.

| Budget | Budget for textures / meshes / animation / sound (MiB) | Frame p50 / p99 / worst (ms) | Streaming p50 / p99 / worst (ms) | Over 16.7 ms | Best quality near the camera |
|---|---:|---:|---:|---:|---:|
| Desktop high | 2048 / 1024 / 256 / 512 | 3.7 / 9.7 / 19.9 | 0.48 / 3.2 / 13.2 | 2 | 88–91% |
| Desktop low | 512 / 256 / 128 / 128 | 3.6 / 8.2 / 14.2 | 0.44 / 2.1 / 10.3 | 0 | 89–91% |
| Mobile | 256 / 128 / 64 / 64 | 3.7 / 7.7 / 13.3 | 0.46 / 2.4 / 9.9 | 0 | 88–91% |
| Web | 128 / 64 / 32 / 32 | 3.4 / 6.2 / 13.7 | 0.47 / 2.1 / 8.5 | 0 | 84–92% |
| Web, 25 ms more for each read | 128 / 64 / 32 / 32 | 2.6 / 4.9 / 10.9 | 0.27 / 1.2 / 8.5 | 0 | 13–14% |

Every budget was filled to within 0.1 MiB and never passed. Each of the first
four flights read about 5 GB. After a jump, all nine cells around the camera had
their best quality after 55–72 frames. The last row is a disk that is too slow for
this flight: a quarter of the near cells show the plain tile, but no frame waits.

[All frame times, budgets and counts](windows-content.json).

What this does not show:

- "Mobile" and "Web" are those budgets on this computer, not a phone or browser.
- The files are probably in the system's file cache, since they were just written.
  The last row is the one that shows a slow disk.
- The slowest streaming frames are the graphics API making a new block of video
  memory, about 9.5 ms each time the total grows. They cause the peaks of the
  desktop budget, which grows for longest. Since these numbers were taken, the
  flight makes the memory of its budget ready before it starts
  (`Device.prepare_memory`, 0.13–0.16 s for 3 GiB). Making 380 textures of
  4 MiB one after another, twelve times each way on the same computer while
  it was in use, the slowest 1 % took 3.7 ms with 2 GiB made ready and
  12.2 ms without. The table has not been measured again.
- The first picture takes 0.55 s, because the GPU programs are made then. It is
  drawn before the flight and not counted.
