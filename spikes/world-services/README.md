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
