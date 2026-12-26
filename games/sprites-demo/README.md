# GPU sprite oracle and throughput probe

From the repository root, set `CARROT_WGPU_LIBRARY` to the [pinned `wgpu-native` provider](../../spikes/viewport/README.md), then run:

```sh
carrot run games/sprites-demo --release --locked
SPROUT_SPRITES_BENCH=100 carrot run games/sprites-demo --release --locked
```

The first run compares every pixel of a small scene: opaque colors and nearest atlas filtering must match all 6,144 RGBA texels **exactly**. The second draws 100,000 alternating visible instances per frame at 1920×1080. The grid occupies a centered 1,600×1,000 area; each cell covers 4×4 pixels without overlap. Frame colors alternate. The last completed target is read once outside the timed interval: every cell center must match its expected color. A skipped device or CPU-composited image is not a pass.

Each sample includes rebuilding all instances, one GPU draw, submission and a queue-completion fence. No pixels are read during measurement. CPU preparation is also reported separately. These are offscreen, CPU-observed completed-frame times, **not** shader timestamps, GPU-only times, presentation or monitor refresh. The frame reports known Carrot payload/target bytes separately; it does not claim exact driver VRAM. Use 100–2,000 measured frames on a dedicated hardware runner (12 warmup frames precede either). CPU fallback, driver, worker count and process RSS must be reported with the results.

### Linux software diagnostic, not a shipping performance baseline

Debian 13, AMD EPYC 9V74, 9 logical CPUs available, Carrot dev `831b822ad5d1` release profile, wgpu-native v29.0.1.1 + Mesa lavapipe 25.0.7 LLVM 19.1.7 Vulkan, `LP_NUM_THREADS=4`. A diagnostics run on the shared machine (12 warmup + 100 completed frames) produced:

| Measurement | Median | p99 |
| --- | ---: | ---: |
| CPU prepare | 3.474 ms | 13.965 ms |
| CPU prepare through GPU queue completion | 93.353 ms | 324.692 ms |

100/100 frames exceeded 16.667 ms (worst 343.994 ms); **this software adapter did not meet 60 FPS**. All 100,000 cells were correct. Instance payload was 6,400,000 bytes on the CPU and 6,400,000 bytes uploaded per frame; color texture payload 8,294,400 bytes. Peak Linux process RSS was 190,088 KiB (includes llvmpipe/driver/host runtime, is not VRAM). Run on physical reference hardware before gating a product release or reporting displayed FPS.
