# Studio interaction profiles

The editor can measure its real native-compiled Radish widget tree without
requiring a display. No user project is selected or altered. Run from the
workspace root with the pinned compiler and a working native toolchain:

```sh
python3 editor/desktop/bench/profile.py --compiler "$CARROT" \
  --machine-id YOUR-UNIQUE-MACHINE --out .sprout/studio-cpu.json
python3 editor/desktop/bench/profile.py --compiler "$CARROT" --gpu \
  --machine-id YOUR-UNIQUE-MACHINE --out .sprout/studio-gpu.json
```

The second command requires a supported real GPU provider (a software Vulkan
adapter is sufficient for diagnostics). It **fails** if the renderer cannot
open; the CPU profile is a separate explicit mode, not a silent fallback.
Both commands build one locked release executable, then run three fresh child
processes by default. Change `--repeat` only when collecting a different
baseline. Runs on the same unique machine and identical compiler/adapter may
be compared; `--baseline .sprout/studio-cpu.json` rejects more than 10% p50 or
p99 regressions for a matching CPU profile. The script validates every sample
count, statistic, startup phase, idle counter and the native correctness
oracle before saving a receipt. A failed comparison still retains the actual
new receipt. Do not compare cloud-Vulkan timings to a physical GPU.

For an already-verified release binary, explicitly identify the source commit:

```sh
python3 editor/desktop/bench/profile.py --compiler "$CARROT" \
  --binary .sprout/studio --source-commit COMMIT --gpu \
  --machine-id YOUR-UNIQUE-MACHINE --out .sprout/studio-gpu.json
# The raw native commands (without the JSON collector):
.sprout/studio --profile-editor
.sprout/studio --profile-editor-gpu
```

The executable digest is recorded, but the caller is responsible for matching
an existing executable to the asserted source commit and release profile.
The script does this automatically when it builds the binary itself.

## What the receipt actually measures

- **Fixture:** a valid, persisted v2 scene in a fresh temporary directory.
  The large project contains exactly 10,000 canonical durable entity IDs,
  one root and 9,999 children, actual spatial positions, and real reflected
  Actor records on the two selected objects. The small project contains the
  actual three-object starter. Fixture construction, saves, and output
  formatting are excluded. There is no game execution or remote content.
- **Startup:** five fresh model mounts of the persisted small scene, plus
  one mount of the large scene, in each already launched process. Stages
  include project open, model/scene load, initial live Radish tree/commit,
  and catalog/recovery worker completion. The OS caches are not flushed.
  This is startup readiness **inside** the process, not cold executable or
  physical window launch time. In GPU mode also record actual device and
  renderer creation and first queue-fenced frame, separately on the large scene.
- **Input:** four warmup cycles and 100 measured cycles. In each cycle a
  verified keyed hierarchy selection, an ordinary paged row
  replacement, and an actual inspector nudge followed by undo exercise real
  pointer Down/Up, hit testing, the Studio reducer and committed Radish frame.
  The test alternates the two reflected actors, checks exact name/selection,
  transform, dirty revision, undo journal and bounded mounted UI tree; the
  complete canonical scene snapshot must match after the interactions.
  The `select`, `page-next`, `nudge`, and `undo` intervals are reported
  separately. Page-back is performed and validated, but not sampled.
- **CPU chrome mode:** same native viewport slot and deterministic Carrot Sans
  font/theme policy as the desktop. `Driver.click` commits Radish frames but
  **does not** rasterize, present a GPU frame, wait for a compositor or measure
  a physical pixel. This isolates UI/command/model work. Driver Down/Up
  commits separately, so a native host batching both may do less layout work.
- **GPU mode:** the same widget action, plus the *actual* `EditorGpu.paint`
  composition of Radish chrome and engine viewport, followed by WebGPU
  queue completion. No CPU readback or artificial frame-limit sleep in the
  timing interval. This is measured input-to-offscreen-completion latency,
  not GPU-only timestamps or physical input-to-photon latency.
- **Idle:** three seconds of actual sleeps using the native host's capped
  250 ms `Program.next_delay_ms`, polling the same Radish sources and logical
  clock. The test requires zero input-independent committed frames and reports
  exact wake count, minimum wait and wall time. The Python collector optionally
  gates the child at the two boundaries using a private stdin handshake. On Windows
  it reads the process times and working set. It reads the Linux child's `/proc/PID/stat` process CPU ticks (all threads) and
  `/proc/PID/statm` resident bytes, reporting CPU percentage relative to one
  core and its tick quantization. This avoids adding HTTP/telemetry dependencies
  to the editor. The boundaries include the tiny handshake costs, not the next
  interaction. Other operating systems or unavailable procfs report explicitly
  unavailable counters, never zero CPU or memory by default. Direct native
  invocations do not block unless the collector's explicit handshake is set;
  they report wall time, wake and redraw counters only. Idle here excludes the
  OS window event queue/compositor and system rendering services.
- **Statistics:** integer elapsed nanoseconds from the monotonic clock;
  p50/p99 use nearest rank. For 100 samples p99 is the 99th sorted sample;
  for the five startup samples p99 is the largest. All measured latency
  points are retained in the JSON file per process, plus pooled percentiles.

The ENGINE.md budgets (16 ms p99 physical input-to-screen, 2 s cold startup,
under 1% real desktop idle CPU) remain distinct. This diagnostic can find
engine/library regressions, but cannot turn software/offscreen results into
those physical qualifications. Run the exact same profile on a supported
desktop, then measure real OS input/presentation and idle with the native
window separately before declaring those budgets met.

## Reference PC (Dec 28, 2026)

The [reference PC](../../../docs/reference-hardware.md) (Ryzen 7 5800X3D, Radeon RX 7800 XT,
Windows 11), a release build with Carrot 0.13.2, D3D12, 10,000 objects, 3 processes of 100
samples each, up to the end of the GPU work:

| Action | p50 | p99 | Slowest |
|---|---:|---:|---:|
| Hierarchy select | 3.6 ms | 5.8 ms | 6.1 ms |
| Next hierarchy page | 2.9 ms | 4.8 ms | 5.5 ms |
| Inspector nudge | 7.9 ms | **13.7 ms** | 17.6 ms |
| Undo nudge | 7.7 ms | 12.3 ms | 15.7 ms |

Half of the nudges move the parent of the other 9,999 objects. They took 21.6 ms at p99
until a group of moves stopped copying the scene and every row it reads.

`window.py` opens a real window, with settings of its own and a copy of the project:

```sh
python editor/desktop/bench/window.py --studio studio.exe
```

| Real window | Measured | Budget |
|---|---:|---:|
| Process start to a drawn workspace, five times | 0.78–0.83 s | 2 s |
| Processor at rest, percent of one core, 15 s | 0.02% | 1% |
| Memory at rest | 204 MiB | |

It counts processor cycles, because the times that Windows keeps miss work that ends between
two clock ticks, and leaves out seconds in which the computer got input: a pointer that
moves over Studio costs some percent. The files were in the system's cache; a first start
after a reboot was not measured, nor was the time from a key to light on the screen, which
adds the wait for the next refresh (up to 6.1 ms at 165 Hz) and the display.

Receipts: [GPU](windows-reference-gpu.json), [CPU only](windows-reference-cpu.json).

## Native Linux diagnostic baseline (Dec 26, 2026)

AMD EPYC 9V74 x86-64 cloud VM, nine available logical CPUs (no CPU affinity
restriction), 9,967 MiB visible memory, Debian Linux 6.18.64, shared host;
pinned Carrot 0.12.1 `857d02a0e024` LLVM 23.1.8 release executable. Actual
GPU: llvmpipe Vulkan software adapter (LLVM 19.1.7, 256-bit; four raster workers).
These were independent fresh processes using the **same executable**
(SHA-256 recorded in both receipts), from the black Studio integration before
final compact-tab adjustment and the isolated singleton command optimization.
The measured source trees are recorded explicitly. Do not treat this as a
before/after comparison of the final editor, or a hardware performance claim.

| Actual 10k-entity action | CPU commit p50 | CPU commit p99 | GPU offscreen p50 | GPU offscreen p99 |
|---|---:|---:|---:|---:|
| Hierarchy select | 2.911 ms | 7.220 ms | 13.461 ms | 30.501 ms |
| Next hierarchy page | 3.038 ms | 8.984 ms | 8.510 ms | 20.222 ms |
| Inspector nudge | 3.742 ms | 8.179 ms | 15.032 ms | 34.283 ms |
| Undo nudge | 3.895 ms | 8.497 ms | 14.752 ms | 40.216 ms |

Every row comprises 100 measured real widget actions (four warmup cycles
excluded). Actual selection, reflected field availability, model transform,
dirty revision, inverse journal, row replacement and the canonical full scene
snapshot all verified. The 10k scene initially mounted **129 Radish nodes**,
not 10k widgets. The small scene mounted 99 nodes. An earlier direct CPU run
had 3.5–4.5ms medians but p99 as high as 54.910ms, retained below rather than
hidden; shared-host scheduling/measurement variation is significant. The
physical 16ms p99 input-to-screen goal remains **unqualified**, and the real
software GPU queue-fenced proxy already exceeds 16ms p99 in all four cases.

| Startup / idle diagnostic | CPU chrome | GPU offscreen |
|---|---:|---:|
| 3-object model ready, p50 of five | 22.643 ms | 11.857 ms |
| 3-object ready, p99 of five | 39.527 ms | 14.507 ms |
| 10k-object ready (one fresh mount) | 250.325 ms | 270.193 ms |
| Large scene/model loading portion | 224.832 ms | 243.107 ms |
| GPU device + renderer creation | — | 212.078 ms |
| First completed GPU frame | — | 87.693 ms |
| Quiescent clock pumps in ~3s | 12 | 12 |
| Committed idle redraws | **0** | **0** |
| Process CPU ticks at rest (100 Hz) | 91 → 91 | 98 → 99 |
| Process CPU, percent of one core | no observed tick | 0.333% |
| Process resident bytes at rest | 31,412,224 → 31,420,416 | 113,868,800 → 113,876,992 |

The Linux CPU tick measurement resolves approximately 0.333 percentage
point over three seconds. No observed tick is **not** a precise zero CPU
claim. Driver idle is not the native desktop event queue. Model readiness is
not cold application launch. All timings and resource measurements are raw
observations of this configuration only; no physical desktop or other OS was
measured.

Receipts: [CPU collector](linux-studio-cpu-baseline.json), [actual GPU queue
completion](linux-studio-gpu-baseline.json), [earlier direct CPU
run](linux-studio-cpu-preliminary.json). Separately, the measured
[singleton command optimization](../../../packages/commands/bench/README.md)
removes the whole-scene clone on one-object edit/undo (>620× command-only
median); there is no claimed end-to-end UI speedup without a new matched
redesigned executable comparison.
