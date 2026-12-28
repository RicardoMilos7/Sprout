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
faster second launch. The forward shader module is created once per renderer;
other stages reuse it. Studio does not allocate or render motion vectors it
never consumes.

### Measure on the target machine

Build a release editor and run from the repository root:

```sh
carrot build editor/desktop --locked --release -o sprout-editor
./sprout-editor --project editor/demo --profile-3d-startup
python3 benches/studio_first3d.py ./sprout-editor --project editor/demo --pairs 3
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
