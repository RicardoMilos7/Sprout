# GPU sprite oracle and throughput probe

From the repository root, set `CARROT_WGPU_LIBRARY` to the [pinned `wgpu-native` provider](../../spikes/viewport/README.md), then run:

```sh
carrot run games/sprites-demo --release --locked
SPROUT_SPRITES_BENCH=100 carrot run games/sprites-demo --release --locked
```

The first run compares every pixel of a small scene: opaque colors and nearest atlas filtering must match all 6,144 RGBA texels **exactly**. The second draws 100,000 alternating visible instances per frame at 1920×1080. The grid occupies a centered 1,600×1,000 area; each cell covers 4×4 pixels without overlap. Frame colors alternate. The last completed target is read once outside the timed interval: every cell center must match its expected color. A skipped device or CPU-composited image is not a pass.

Each sample includes rebuilding all instances, one GPU draw, submission and a queue-completion fence. No pixels are read during measurement. CPU preparation is also reported separately. These are offscreen, CPU-observed completed-frame times, **not** shader timestamps, GPU-only times, presentation or monitor refresh. The frame reports known Carrot payload/target bytes separately; it does not claim exact driver VRAM. Use 100–2,000 measured frames on a dedicated hardware runner (12 warmup frames precede either). CPU fallback, driver, worker count and process RSS must be reported with the results.

### On a graphics card, in a window

```sh
SPROUT_SPRITES_WINDOW=1200 carrot run games/sprites-demo --release --locked
```

This rebuilds and shows the same 100,000 sprites in a real window that waits for the display, and times one shown frame to the next. Radeon RX 7800 XT, Dx12, 165 Hz, Windows 11, a 1600×1000 window, December 28, 2026:

| 100,000 sprites, all rebuilt each frame | Median | p99 | Worst | Over 16.7 ms |
| --- | ---: | ---: | ---: | ---: |
| Shown in the window, three runs of 1,200 frames | 6.07 ms | 6.18–6.33 ms | 8.2 ms | 0 of 3,600 |
| Offscreen until the GPU is done, three runs of 1,000 | 3.78–4.25 ms | 5.1–7.4 ms | 35.4 ms | 1 of 3,000 |
| Offscreen, retained layer, all colors change | 0.84–0.85 ms | 1.5–1.7 ms | 5.1 ms | 0 of 3,000 |

So the window keeps the display's 165 frames a second, and the display sets the pace. The process used at most 178 MiB of memory. A browser and a recorder were open, using about 2 of the 16 processors. Another build was just ending when the first offscreen run started, and one reading between the window runs showed 8 busy processors. While that build kept 13 of them busy, the median stayed the same but up to 208 of 1,200 frames took longer than 16.7 ms. [Every run](benchmarks/radeon-windows.json).

### Linux software diagnostic, not a shipping performance baseline

Debian 13, AMD EPYC 9V74, 9 logical CPUs available, Carrot dev `831b822ad5d1` release profile, wgpu-native v29.0.1.1 + Mesa lavapipe 25.0.7 LLVM 19.1.7 Vulkan, `LP_NUM_THREADS=4`. A diagnostics run on the shared machine (12 warmup + 100 completed frames) produced:

| Measurement | Median | p99 |
| --- | ---: | ---: |
| CPU prepare | 3.474 ms | 13.965 ms |
| CPU prepare through GPU queue completion | 93.353 ms | 324.692 ms |

100/100 frames exceeded 16.667 ms (worst 343.994 ms); **this software adapter did not meet 60 FPS**. All 100,000 cells were correct. Instance payload was 6,400,000 bytes on the CPU and 6,400,000 bytes uploaded per frame; color texture payload 8,294,400 bytes. Peak Linux process RSS was 190,088 KiB (includes llvmpipe/driver/host runtime, is not VRAM). Run on physical reference hardware before gating a product release or reporting displayed FPS.

### Retained versus streamed: same visible changes

Keep the command above as the streaming control. For an otherwise identical scene whose colors all change each frame, run:

```sh
SPROUT_SPRITES_BENCH=100 SPROUT_SPRITES_RETAINED=colors carrot run games/sprites-demo --release --locked
# Optional distinct workload: neither positions nor colors change
SPROUT_SPRITES_BENCH=100 SPROUT_SPRITES_RETAINED=static carrot run games/sprites-demo --release --locked
```

On the same software/host configuration above, six fresh release processes ran stream, retained, retained, stream, stream, retained. Each had 12 warmup and 100 completion-fenced samples; all 100,000 visible cell colors checked correctly **in every process**. Medians of the three per-process statistics (not pooled percentiles):

| Per-process statistic | Stream (all colors change) | Retained (same changes) |
| --- | ---: | ---: |
| CPU prepare p50 / p99 | 3.588 / 19.671 ms | 0.442 / 10.029 ms |
| Completed frame p50 / p99 | 83.106 / 365.332 ms | 42.600 / 219.205 ms |
| Uploaded instance bytes/frame | 6,400,000 | 400,000 |
| Process peak RSS | 184,296 KiB | 121,216 KiB |

The static comparison uploaded **zero** instance bytes after warmup, with a completed-frame p50/p99 of 46.754/184.355 ms in one run. That is a different workload, not evidence that no updates are faster than updates. On this shared virtual machine **none of these runs meets 60 FPS**; do not infer monitor refresh, dedicated-GPU performance or VRAM from software-adapter timing/RSS. [Individual trials, hardware and protocol](benchmarks/lavapipe-linux.json).

For the equivalent cooperative Wasm/canvas pathway, including a real WebGPU validation error and independent browser canvas snapshot, see the [browser sprite oracle](../sprites-web/README.md).

### Two changing cells in a retained 100,000-sprite layer

The two modes below run the **same release executable and identical visible scene**. A 400×250 target contains 100,000 non-overlapping 1×1 sprites; only the colors of the first and last sprite change. The control coalesces all dirty slots into one span. The default retains up to eight disjoint spans per stream, including these two single-slot writes.

```sh
SPROUT_SPRITES_BENCH=100 SPROUT_SPRITES_RETAINED=single-span carrot run games/sprites-demo --release --locked
SPROUT_SPRITES_BENCH=100 SPROUT_SPRITES_RETAINED=sparse carrot run games/sprites-demo --release --locked
```

Counterbalanced A/B/B/A/A/B on software Vulkan, four llvmpipe workers, Carrot `857d02a0`. Each fresh process drew 12 warmup + 100 completed frames, then read the finished image once and checked **all 100,000 cells**. Medians of the three per-process statistics:

| Per-frame measurement | Single span | Sparse |
| --- | ---: | ---: |
| Uploaded color bytes / writes | 400,000 / 1 | 8 / 2 |
| CPU submission p50 / p99 | 175 / 1,926 µs | 119 / 2,774 µs |
| GPU-completion fence included p50 / p99 | 43.558 / 164.690 ms | 45.399 / 132.897 ms |

This saves **99.998% of transfer bytes on this sparse-edit workload**. Submit medians fell, but queue completion did not consistently get faster on the shared software adapter; no FPS or hardware speedup is claimed. [Per-trial values and host](benchmarks/lavapipe-sparse-linux.json). Applications can select one to eight spans to trade transferred data against queue calls. Dense and unchanged streams still make one or zero writes, respectively.
