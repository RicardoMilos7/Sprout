# GPU viewport in a Radish window (M0)

The **Pause / Resume** button belongs to Radish. The moving green marker below it is drawn by the engine into a GPU texture. They share one window and one device; no second window, child window or CPU pixel bridge is involved.

From this directory, using the repository’s pinned Carrot toolchain and its matching official packages:

```sh
carrot fmt --check .
carrot check . --tests
carrot lint .
carrot test .
carrot build . --release -o viewport
./viewport
```

A desktop session, compatible display driver, and the Carrot GPU package’s **wgpu-native v29.0.1.1** provider are required to run the window. To obtain the checksum-pinned library using a matching Carrot checkout on Linux/macOS, run `export CARROT_WGPU_LIBRARY="$(python3 "$CARROT_SRC/packages/gpu/tools/provider.py" "$HOME/.cache/sprout-wgpu")"`. On Windows PowerShell, set `$env:CARROT_WGPU_LIBRARY` to the DLL path printed by that script. No provider is downloaded by the build. Startup prints the adapter, backend and whether it is software. Display/device errors fail visibly; this spike never switches to a CPU scene renderer.

## Render graph

1. Radish's retained tree computes the bounds **and parent clip** of the keyed scene pane, including scale and resize. Pointer input is dispatched back to Radish; click the button to stop or restart scene motion.
2. On UI damage, `Renderer.draw_gpu` updates an isolated chrome texture. External drawing must not mutate Radish’s retained attachment.
3. The engine submits its own animated pass into a separate pane-sized sampleable texture. A clipped compositor batch samples chrome, then scene, into a third texture. Its UVs crop rather than rescale a partially visible pane. The windowed code calls `Surface.try_present` directly; it never maps or reads a framebuffer. The tiny immutable white texture is uploaded once per device, not once per frame.
4. Resizing replaces size-dependent targets; zero-area windows suspend presentation. Occlusion, suspended surfaces and timeouts do not count as successful presentations. GPU errors unwind the spike rather than spinning. The caller-owned host outlives the surface; the two documented unsafe calls bind the native window or its Metal layer.

This proves a path for a **dedicated, non-overlapping editor pane** on one device. The reserved rectangle is composited above the chrome: future popovers that overlap it need explicit layer ordering. This is not GPU-handle sharing between the editor and an isolated game process. An editor-local preview can render data received from that process; exporting its actual GPU frames would be a different test.

## Verification and measurement

* `SPROUT_VIEWPORT_OFFSCREEN=1 ./viewport` runs the two-frame GPU pixel oracle without a display and exits. This diagnostic intentionally reads its results **after** drawing; it verifies the marker moves and the toolbar stays byte-identical. Its readbacks are not compiled into the windowed presentation path’s call graph. A software adapter is useful for correctness but not evidence of hardware performance.
* `SPROUT_VIEWPORT_MEASURE=1 ./viewport` opens the actual window, excludes 60 startup intervals, then measures 1,000 successful consecutive-present intervals. It prints nearest-rank p50, p99, p99.9, worst interval and the count above the refresh budget (16,667 µs by default; set `SPROUT_VIEWPORT_HZ=144` for a 6,945 µs budget on a 144 Hz display). Invalidated sequences (e.g. occlusion or pausing) are not timed. These are **CPU-observed successful presentation intervals**, not GPU timer queries, physical scanout or input-to-photon latency.
* For a hardware run, use release mode, record the OS, compiler pin, GPU/driver, refresh rate, drawable extent and scale. Leave the window visible and playing throughout the timed run; separately try button activation, display-scale changes, minimize/restore, rapid resize and clean close. Record performance only against matching hardware/refresh settings; a successful build or an offscreen oracle does not establish full-refresh presentation.

On Windows PowerShell, the equivalent hardware run is:

```powershell
carrot build . --release -o viewport.exe
$env:CARROT_WGPU_LIBRARY = python "$env:CARROT_SRC/packages/gpu/tools/provider.py" "$env:LOCALAPPDATA/Sprout/wgpu"
$env:SPROUT_VIEWPORT_OFFSCREEN = "1"
.\viewport.exe
Remove-Item Env:SPROUT_VIEWPORT_OFFSCREEN
$env:SPROUT_VIEWPORT_MEASURE = "1"
$env:SPROUT_VIEWPORT_HZ = "60" # Use the monitor's actual refresh rate.
.\viewport.exe
```

* `SPROUT_VIEWPORT_ALONE=1` beside `SPROUT_VIEWPORT_MEASURE=1` draws the same scene over the whole window without Radish, to compare its pacing with the embedded one. `SPROUT_VIEWPORT_COST=1 ./viewport` compares them without a window: 1,000 frames of each at 960×600, taken in turn, each timed from its first command until the GPU has finished it.

### Physical Windows result (2026-12-28)

Windows 11 Pro 26300, AMD Radeon RX 7800 XT, DirectX 12, 165 Hz display, 960×600 logical window, release build with Carrot 0.13.2, wgpu-native v29.0.1.1. The offscreen oracle passed on the same GPU.

| On screen, 1,000 successful presents each | p50 | p99 | Worst | Above 6,250 µs |
| --- | ---: | ---: | ---: | ---: |
| Scene alone, runs 1 and 2 | 6,069 / 6,069 µs | 6,174 / 6,208 µs | 8,891 / 9,576 µs | 3 / 7 |
| Embedded in Radish, runs 1 and 2 | 6,069 / 6,068 µs | 6,197 / 6,184 µs | 9,448 / 6,474 µs | 8 / 1 |

| Until the GPU has finished, 1,000 frames each | p50 | p99 | Worst |
| --- | ---: | ---: | ---: |
| Scene alone | 198 µs | 698 µs | 998 µs |
| Embedded, only the scene moves | 305 µs | 884 µs | 1,627 µs |
| Embedded, Radish repaints its controls | 318 µs | 880 µs | 1,366 µs |

Both follow the display; embedding adds about 0.1 ms to a frame. The running window (125% display scale) was then resized 200 times in about two seconds, minimized, restored and closed through Win32 calls: the marker and the scene were in the window's pixels after each step, it used 0 ms of CPU while minimized for 1.5 s, and it exited with code 0.

### First recorded evidence

On Linux x86-64, Carrot dev 0.12.1 (`831b822ad5d1`, LLVM 23.1.8) built this native executable against its matching official packages. Both offscreen frames went through wgpu-native v29.0.1.1 and Mesa lavapipe 25.0.7 (`llvmpipe (LLVM 19.1.7, 256 bits)`, Vulkan, **software adapter**). At 256×192 the left and right probes exchanged the expected green marker and dark scene RGBA values, and every pixel above the pane stayed unchanged. With no display the normal executable exited 1; forcing the headless window backend also exited 1 with `Headless window has no native GPU surface`, not a fallback or successful presentation.

The host disallowed Xvfb's local display sockets. No interactive Linux window, Windows/macOS surface, physical GPU, scanout timing, or displayed FPS has been verified here. Keep the hardware acceptance step open.

On the same pin the package passed formatting, `carrot check . --tests`, lint (no warnings), and **6/6 native tests**, including the retained Radish resize/pause test. Run the native suite, not only the interpreter, to exercise that case.

For a Linux CI display smoke in an environment that permits local X11 sockets, install `xvfb xauth mesa-vulkan-drivers libvulkan1` from the distribution, configure the pinned provider as above and run:

```sh
SPROUT_VIEWPORT_OFFSCREEN=1 ./viewport
xvfb-run -a -s '-screen 0 1280x720x24 -nolisten tcp' env SPROUT_VIEWPORT_MEASURE=1 ./viewport
```

The first command must pass the pixel oracle; the second must reach 1,000 successful intervals and exit zero. A virtual display is a native-surface correctness smoke, not a physical-monitor performance gate.
