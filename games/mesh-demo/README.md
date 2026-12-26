# Stage-A offscreen GPU test

```sh
carrot test packages/render3d --locked
carrot run games/mesh-demo --locked
```

A real native `gpu` adapter is required (Mesa software Vulkan also works).
The program imports a CC0 GLB through the official glTF loader, cooks a
Sprout mesh, uploads it and registers its device vertex buffer. Every frame
uses `RenderQueue` and `ForwardRenderer`. Golden checks cover occlusion,
instancing, culling, masked/selectively blended geometry in depth order,
current/previous translation encoded into a separate motion surface (including
zero-code background); per-light frames cover absent, directional, point,
forward and backward spot. Brightness checks exclude clear pixels. The
orthographic square/triangle oracle compares all 4,064 non-boundary samples
in each 64×64 attachment; the 32 diagonal samples lie exactly on a shared edge.
Colors allow one quantization unit, two after blending, with exact background.
No window, physical display or 10k-mesh frame budget is implied by passing.

The same command feeds the actual renderer's color, motion and depth into the GPU temporal pass. A second 8×4 scene compares **every output channel** against the CPU linear-light variance-clipped reference, including a one-pixel shift and row-edge/out-of-bounds and invalid motion. A depth jump and a camera cut must match current color exactly; a minimum number of changed channels prevents a pass-through shader from passing. Test-only readback happens after each resolve, not in the renderer.
