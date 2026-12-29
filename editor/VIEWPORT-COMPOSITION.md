# Studio scene composition

The native Studio renders Radish chrome and Sprout's reusable GPU scene
attachments on one device. The ordinary frame samples a single clipped scene
texture using its original UVs. No CPU readback is used during presentation.
The 3D orientation badge shares the same clipped composite, and does not
intercept pointer events.

Menus, popups and tooltips paint above the scene. After drawing the chrome, the
compositor asks Radish for the floating surfaces of that exact frame
(`Renderer.painted_overlays`) and samples only the scene regions they leave
uncovered. Opening, moving or closing one never changes the scene's UV mapping.
Soft shadows are cut at the surface's edge. A blocking dialog, or a frame that
Radish cannot describe, leaves the complete Radish frame visible. An excessively
fragmented scene also fails closed rather than overpainting a menu.

## Verification

Run the native editor test suite and the original real-GPU smoke oracle:

```sh
carrot test editor/desktop --locked
carrot run editor/desktop --locked -- --project editor/demo --gpu-smoke
```

The rectangle-subtraction unit oracle checks each of 616 physical pixels
against the union of three overlapping and partially clipped occluders.
It requires every uncovered pixel to belong to exactly one emitted region.
Additional tests cover fractional density rounding, an actual Radish portal
flipped above its low anchor, and the focus change from an accepted scene
pointer capture (ignored presses must leave field focus unchanged).

The GPU smoke test also hovers a tool button until its tooltip falls on the scene,
and requires those pixels to match a Radish-only rendering.

For native visual verification, open the Asset Library's folder, type or
sort dropdown near the bottom of the window. Ensure the dropdown has
enough choices to flip upward into the scene, using an in-memory fixture if
needed. The popup must remain readable and clickable above the actual 2D
or 3D GPU scene; the obscured scene must reappear in place when the popup
closes. An independent GPU pixel check should compare the popup/scene
intersection interior to a fresh Radish-only rendering of the same mounted
tree, and check unchanged scene pixels outside the covered area. This is
separate from physical display/device testing.

## The first 3D frame

On native **D3D12, Metal and Vulkan**, opening the first 3D pane immediately
shows **Preparing 3D view…**. Studio keeps handling events, editing, docking,
resizing, closing and painting the UI. A worker prepares the *actual* scene on
the selected device: the forward renderer, requested lighting variants, assets,
shadow draws and first submitted frame. It waits for the queue before handing
the device back. This is not a thumbnail or a separate throwaway device.

Only the loading UI takes a temporary software path. The normal viewport still
composites GPU attachments directly without a GPU-to-CPU readback. A code
window can stay open or open during preparation. Native surfaces and UI trees
never leave the event thread; existing GPU handles are dormant until the
worker joins. A resize, changed selection or edited scene invalidates the
captured frame. A driver setup error leaves the document open, with a Retry
button rather than a loop. A GL adapter keeps the owner-thread path: moving a
thread-affine GL context is not safe.

Within one process Studio retains the pipelines and scene attachments. Returning
to an unchanged tab reuses the result. Across launches the pinned Carrot GPU
package does not expose a serializable native pipeline cache; process-local
WebGPU handles cannot safely be written to disk and reopened. Drivers may
cache their own machine-specific binaries, but Studio does not promise a
faster second launch. On Direct3D 12 it cannot be: the time goes to turning HLSL
into bytecode with Microsoft's FXC before the driver sees anything, and
`wgpu-native` 29 implements pipeline caches for Vulkan only. The work itself
has to be small instead. The forward shader module is created once per renderer;
other stages reuse it. Studio does not allocate or render motion vectors it
never consumes.

### Measure on the target machine

Build a release editor and run from the repository root:

```sh
carrot build editor/desktop --locked --release -o sprout-editor
./sprout-editor --project editor/demo --profile-3d-startup
python3 benches/studio_first3d.py ./sprout-editor --project editor/demo --pairs 3 --budget-ms 5000
carrot run packages/render3d --example pipeline_cost --release --locked
./sprout-editor --project editor/demo --window-smoke
```

On Windows use `sprout-editor.exe` and `python`. The probe starts from a
rendered 2D tab, dispatches the real command, paints loading chrome, edits the
filter and switches tabs while waiting, then requires a completed 3D GPU
frame. It checks that an unchanged tab reopens without another scene pass and
that moving the camera does issue one. The probe is offscreen: it measures
neither OS compositor latency nor physical click-to-photon timing.
`--window-smoke` tests actual surface presentation separately, including the
sibling code window. It reports the exact failed phase; budgets are 15 s for
first 2D, 40 s for first 3D, 15 s for the sibling and 5 s for close. Loading
frames alone cannot pass the smoke check.

`FIRST_3D` separates resource creation, WGSL module creation, base pipelines,
remaining scene/lighting setup, first draw submission and queue completion.
These are **wall times at API boundaries**: a driver can defer work, so a long
queue wait by itself does not prove that WGSL translation or GPU shader
execution was the cause. `FIRST_3D_TAB` reports owner-thread dispatch/loading,
time to a real frame, and the same-process warm tab. Use paired fresh processes
for cold/warm launch comparisons, not only a same-process tab switch. The
Python runner controls Mesa's cache directory only; it does not purge a
Windows/Metal/system cache.

The budget is **5 s** to the first real 3D frame on a hardware GPU, in every
launch. `--budget-ms` makes the runner fail above it. `pipeline_cost` times each
shader entry on its own, to find which one grew.

### What the Windows profile found

On an RX 7800 XT with Direct3D 12, a release build took **14.9 s**. Creating
pipelines took 14.6 s of that, on one CPU core inside `d3dcompiler_47.dll`; the
WGSL module took 3 ms, the first draw 0.33 s and the GPU wait 3 ms. The cause was
the material map sampling: twenty texel fetches with their wrapping and
sRGB decoding, written out separately and inlined for each of five maps. It is
now one fetch in a loop, with the same filtering.

| | Before | After |
| --- | --- | --- |
| First 3D frame, quiet machine | 14.9 s | **2.6 s** first, **2.5 s** second launch (medians of 3) |
| First launch of a new build | not measured | 3.4 s |
| `--window-smoke`, quiet or tests running | 14.5 s | 2.5 to 3.5 s |
| Other work on the machine | 35.5 s, and one run over 40 s | 3.4 to 4.9 s with 14 of 16 threads busy |

The second launch is no faster because FXC runs again each time. The driver's
own cache was not purged. [Raw samples and limits](../benches/baselines/studio-first-3d-windows-dx12.json).

Two more costs went on 29 December 2026. The renderer always compiled its plain
colour pipeline, which a view with ambient occlusion never draws with; now the
first frame that needs it does. And a lit shader calls `sample_map` from one
place, in a loop over its five maps, instead of five times. On the same machine
`fs_color` compiles in 0.7 s instead of 1.1 s (best of 3). The exported
third-person starter, which opens a second device for its check picture, went from
5.0 s to 2.7 s between its window and its end (medians of 3). Its pictures stayed
identical, as did 72 pictures with every wrap and filter mode, at three distances,
with none, one, four or five maps, with and without occlusion. Drawing them at
1600×900 took as long as before. Studio's own first 3D frame was not measured again.

### What the Linux profile found

On Mesa 25.0.7 llvmpipe/Vulkan, the first 3D tab took a median **10.79 s**
with a fresh driver cache and **1.33 s** after starting a second Studio process
against that cache. The cold owner dispatched in **6.10 ms** and finished
painting the loading UI in **51.88 ms**. It accepted edits while preparing;
returning to the already-open tab took **4.34 ms**. The first 3D queue wait
was **9.41 s** cold versus **140 ms** after cache reuse. Creating the WGSL
module itself took **4.23 ms** cold. These are medians of three independent
pairs on a shared host, not a speedup over an older Studio revision. A separate
`--pairs 1 --mesa-stats` run recorded 5 disk shader-cache hits and 39 misses
on first launch versus 44 hits and zero misses on second launch. These are
driver-reported counts across the full process; they do not assign each
individual compile to an API call.

[Raw samples, build flags, hardware and check commands](../benches/baselines/studio-first-3d-linux-vulkan.json).
All six runs used the original device, rendered a real scene and invalidated it
after a camera move. This is a development build on a **software GPU**. It
does not substitute for the reported Windows/DX12 release workload, Apple
Metal, physical display latency, or the native window smoke.

### Native ownership and shutdown invariants

- wgpu 29's native [Device](https://docs.rs/wgpu/29.0.1/wgpu/struct.Device.html)
  supports thread transfer. The [pinned wgpu-native implementation](https://github.com/gfx-rs/wgpu-native/blob/v29.0.1.1/src/lib.rs)
  holds device/resource context references and protects its error sink. This
  alone does **not** make every Carrot wrapper or platform window thread-safe.
  Sprout uses only a move-only, non-cloneable handoff on the three named
  native backends. It never uses the native handles directly.
- No open pass or encoder, mapped buffer, live platform surface, open
  [WebGPU error scope](https://webgpu-native.github.io/webgpu-headers/Errors.html)
  or UI callback is moved. Previously submitted work may complete on the original
  retained device. Studio does not push an application error scope. The native
  window remains on its original thread.
  The two presenters release their swapchains before software drawing; a
  separate CPU renderer never touches the dormant GPU chrome.
- Only a fully owned CPU scene snapshot crosses into the worker. The worker
  returns its original device and device-local objects, not raw handles
  disguised as integers, a second device, or read-back frame pixels.
  The probe both composites into the original target and reads a known RGBA
  sentinel created **before** the handoff; the native smoke requires actual
  successful presentations of both the loading UI and the 3D scene.
- Polling never waits. Closing makes no further GPU calls until completion.
  A non-cancellable driver call cannot be killed safely; early-return cleanup
  joins the one worker before other native objects drop. A new tab request
  cannot launch another job until the earlier one returns. Model/camera
  stamps ensure a stale snapshot is not reused as the current scene.
