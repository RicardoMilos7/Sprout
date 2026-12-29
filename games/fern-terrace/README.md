# Fern Terrace

An original little native 3D garden platform adventure. Collect three gold
seed pods from the stone terraces, then reach the garden gate. The first
step is walkable, the middle terrace needs a real jump, and the final low
step leads to the gate. If you fall off the island you respawn at the entrance;
R starts a fresh game.

![Actual start scene: mint sprout with orange scarf, three golden pods along green island terraces, faceted trees and the distant gate](docs/start.png)

*The game's own picture, read back from a Radeon RX 7800 XT. Original geometry,
palette and pixel lettering.*

## Play

1. Install the [pinned Carrot compiler](../../docs/development.md), and
   build/stage the exact Jolt archives using [the physics verification
   command](../../packages/physics/README.md#native-setup); set `LIBRARY_PATH`
   (Unix) or `LIB` (MSVC) to the staged directory.
2. Install the checksum-pinned wgpu-native provider and set
   `CARROT_WGPU_LIBRARY` as described in the
   [viewport setup](../../spikes/viewport/README.md). Run in a desktop
   session on a supported OS with a working graphics driver.
3. From the repository root:

   ```sh
   carrot run games/fern-terrace --locked --release
   ```

| Control | Action |
| --- | --- |
| W / A / S / D | Camera-relative move |
| Q / E or Left / Right arrows | Orbit the camera |
| Space | Jump from native walkable support |
| R | Restart |
| Esc | Exit |

Unfocused or hidden windows pause the fixed simulation. The renderer resizes
with the real window target. One-shot jump/reset edges survive zero-tick
presentation wakes and are consumed once; focus loss clears them. The game runs
at 60 ticks a second and the picture blends the last two, so motion stays even
on a faster display. There is
no fallback that pretends a window opened or presented successfully.

![Actual victory scene: all three seed indicators gold, player on the final terrace below the gold gate and YOU WIN banner](docs/won.png)

## Frame times

```sh
carrot run games/fern-terrace --locked --release -- --frame-times 3000
carrot run games/fern-terrace --locked --release -- --window-times 1200
```

Both play the script that wins the game, over and over, at 1920×1080 with two
2048-pixel shadow cascades. The first counts from the start of a tick until the
GPU has finished its picture, one frame at a time. The second is the real window
and counts from one shown frame to the next. The
[reference PC](../../docs/reference-hardware.md) (Radeon RX 7800 XT, Dx12, 165 Hz),
December 29, 2026:

| 1920×1080 | Median | p99 | Worst | Over 16.7 ms |
| --- | ---: | ---: | ---: | ---: |
| Until the GPU is done, three runs of 3,000 | 0.72–0.79 ms | 1.3–1.7 ms | 11.5 ms | 0 of 9,000 |
| of that, simulation and submission | 0.37–0.44 ms | 0.6–1.0 ms | 3.4 ms | 0 of 9,000 |
| Shown in the window, six runs of 1,200 | 6.07–6.08 ms | 8.8–14.8 ms | 417 ms | 14 of 7,200 |

The window keeps the display's 165 frames a second. The PC was in use: other
programs took 3% to 48% of the processor. Ten of the 14 late frames came in the
run at 48%, and one frame in another run waited 417 ms. The cause of that one was
not found; offscreen, no frame of the same game took more than 11.5 ms. The
process used at most 190 MiB. [Every run](benchmarks/radeon-windows.json).

This is a small scene on a fast graphics card. It says nothing about slower ones,
other systems or phones, and the draw lists are still built again every frame.

## Engine integration

- [`course.ct`](src/course.ct) is the original shared course layout.
  [`game.ct`](src/game.ct) owns the real native `World3D`, two-triangle
  Jolt `MeshShape` ground, bulk-published three static terraces, one dynamic
  sphere and `CharacterVirtual` capsule. Character movement/ground/step/jump
  are native physics, not the editor preview. Logical seed/goal proximity
  checks use native capsule feet. Camera obstruction uses a native sphere
  cast. The fixed 60 Hz simulation needs neither a GPU nor a display.
- [`art.ct`](src/art.ct) creates original cube/octahedron meshes via
  `MeshData`, retains mesh buffers/materials, and feeds `RenderQueue` and
  `ForwardRenderer`. The forest, island, palette, seeds, avatar, actual
  moving sphere and victory gate are original procedural game geometry.
  Real GPU procedural sky, PBR light, two directional shadow cascades and
  texture copy are used. Collider/visual terrain top and terrace extents
  match; ornamental trees, railings and pavers are decorative.
- [`hud.ct`](src/hud.ct) uses original geometric pixel lettering and
  seed icons through the public sprite overlay. [`controls.ct`](src/controls.ct)
  maps real window event values to normalized tick actions, and
  [`host.ct`](src/host.ct) uses `DesktopWindows`, `FixedClock` and the real
  GPU target/present lifecycle, without accessing renderer or physics FFI.

## The beetles: authored obstacles, paths and animation

Two jewel beetles patrol the opposite sides of the playable island. Each asks
`sprout_nav` for a new path only when leaving a rest stop. The baked obstacle
rectangles come from the same three terraces used by the Jolt bodies and are
inflated by the actor radius. The beetles use crowd steering (non-damaging;
they aren't separate Jolt bodies). In [patrol.ct](src/patrol.ct), each
`AnimStateMachine` crossfades the original *Rest* and *Scuttle* tracks. Try
tweaking `body.lift` or `leg.stride`: the body and opposing pairs of feet in
the game use those exact sampled values. All motion is fixed-step, independent
of display refresh rate.

```sh
carrot run games/fern-terrace --locked -- --patrol-replay
```

On Linux x64, pinned Carrot `9a1bbdf13357`: **1,200 ticks, 6 completed
detours, 14 animation transitions and 164 blended agent-frames** across both
beetles. The pose digest was **6865643865913293276** on repeat runs. Every
movement segment is checked against the navmesh; a separate distance test
uses the original physical terrace boxes. Each completed route must visit a
different Z and use multiple waypoints, so walking straight through the wall
would fail. These are replay checks, not CPU/GPU timings.

## Separate verification gates

```sh
# Native Jolt replay and logical input tests, no GPU/display needed:
carrot test games/fern-terrace --locked
carrot run games/fern-terrace --locked --release -- --replay
carrot run games/fern-terrace --locked -- --patrol-replay

# Actual software or hardware GPU pixel oracle, no native surface needed:
carrot run games/fern-terrace --locked --release -- --offscreen

# Save the two actual packed 640×360 RGBA8 images (prefix is optional):
carrot run games/fern-terrace --locked --release -- --offscreen fern-frame

# Actual desktop surface; must present once before passing:
carrot run games/fern-terrace --locked --release -- --smoke
```

The headless replay walks the first terrace, jumps the tall native barrier,
collects three seeds and wins. Tests compare repeat state, prove that
walking without a jump cannot pass the high terrace, exercise orbit-relative
input, actual falling/restart and logical keyboard-event replay/focus loss.
The offscreen oracle runs the same native Jolt simulation and same painter
as the window host, verifies actual 3D pixels and exact HUD state, and reads
back both start and victory frames. The PNGs above are direct lossless
encodings of those returned RGBA8 bytes.

Observed Linux native, Carrot `857d02a0e024`, Jolt 5.3.0, Vulkan llvmpipe:
300 fixed ticks, three seeds, one jump, zero deaths, won, final feet
`(0, 1.2500001, -4.1462674)`. Software pixel verification is independent of
physical presentation or GPU frame performance. No physical Windows/macOS,
Linux display, mobile device, or physical keyboard runtime has been
claimed here; those need their own `--smoke` and human-play checks. The
example retains uploaded meshes/materials, but rebuilding render/shadow
queues per frame is not a zero-allocation or frame-budget claim.

The actual projected gold seed neighborhoods contain **117 / 77 / 51**
gold-material pixels, and the final victory gate contains **158**. The
projected avatar neighborhoods contain **936 / 936** mint and **398 / 400**
coral pixels across the two rendered frames. Exact empty/collected HUD icon
samples and victory lettering pass. **112,776** scene pixels in the original sample (outside the
HUD) differ between the native replay states. Pixel-class thresholds are
purposefully semantic rather than a claim of identical whole-screen bytes
on different GPU drivers.

Verification at the pinned compiler: **4/4 locked Debug and 4/4 locked
Release tests passed**, formatting/check/lint and unsafe-inventory clean.
The optimized executable's `--replay` passed with both GPU provider and
display variables unset; two independent `--offscreen` executions produced
the identical semantic pixel counts above. Native `--smoke` was attempted
on the headless host and correctly exited 1 with `No desktop display found`;
this is a desktop-environment requirement, not an offscreen success or a
physical-display result.


On the current pin (`9a1bbdf13357`), all **5 native Debug tests** passed and
the original 300-tick player replay still wins with three seeds, one jump and
zero deaths. The updated PNGs are the actual 640×360 GPU readbacks with the
patrol present. Vulkan llvmpipe reproduced the seed, avatar and gate counts;
**112,794** scene pixels changed between start and victory. With scene,
lighting, tick and camera held fixed, removing the south beetle changed
**310** pixels in its projected neighborhood; changing only its sampled
body/feet pose changed **307**. No physical display or hardware GPU result is
implied.

On Windows with a Radeon RX 7800 XT (Dx12, Carrot `88ec79a98e23`, December 29,
2026), `--replay`, `--patrol-replay`, `--offscreen` and `--smoke` all pass with the
same replay result and pose digest. The shadow maps grew from 512 to 2048 pixels
that day, so a few counts moved: **384 / 383** coral pixels, **262** beetle body
pixels, **285** changed by its gait and **109,435** scene pixels between start and
victory. The two pictures above are from this run.
