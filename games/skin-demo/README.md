# A leaf that moves on the GPU

A complete small example of uploading a deformable mesh, sampling an
animation, sending just joint matrices and morph weights each frame, and
drawing it through the ordinary Sprout forward renderer.

```sh
carrot run games/skin-demo --locked --release
```

You need a native adapter exposed through Carrot's official `gpu` provider;
a headless Vulkan software adapter works. No display, audio device or new
engine dependency is required. The authored CC0 fixture in [main.ct](src/main.ct)
has two joints (stem/tip), mixed weights, per-vertex UV/color, and two signed
morph channels. It needs no external model or image.

The executable first checks **GPU buffer readback** at nine sampled times and
one additional pose with mirrored nonuniform scales. Positions must match the
portable CPU skinning reference; normals must match an independent analytical
inverse-transpose calculation. Texture coordinates and colors must stay exact.
Invalid weights, positive-weight joint IDs, mismatched channels, and NaN must
not turn into a plausible draw. A second readback proves a bad frame left the
previous geometry intact.

It then uses the actual forward color attachment. With the same mesh ID,
material, camera, queue and instance transform, only the joint palette/morph
weights change: the leaf moves from left to right with no silhouette overlap.
On Linux **Mesa Vulkan llvmpipe (LLVM 19.1.7)**, the 64×64 attachment had
**267** colored pixels at rest and **374** at the endpoint (**0** common).
This is a software WebGPU/Vulkan rendering receipt, not physical-adapter
timing, browser/mobile coverage, or evidence of animated GLB decoding.
Upstream animated-file support is tracked by [Carrot #2169](https://github.com/RicardoMilos7/carrot/issues/2169).

### Repeated-pose cost

A paused or stepped animation reuses the already deformed buffer. Neither a
new GPU submission nor a sun-shadow invalidation is needed for an identical
validated frame. To reproduce the isolated cost on the same release binary,
run once with `SPROUT_SKIN_BENCH=forced` and once with
`SPROUT_SKIN_BENCH=cached`; the former explicitly invalidates on every
application. Each `idle` CSV row contains CPU submission and total fenced
microseconds for **128 repeated applications**, not one frame.

On the shared Linux llvmpipe adapter, four interleaved release runs per mode,
two warmup and eight measured batches each, had fenced batch medians
**17,982 µs forced vs 8 µs cached** (32 batches per mode; all four pairs
favored caching). Both paths kept identical GPU readbacks and the same two
silhouettes. This isolates an already-stationary three-corner mesh; it is
**not** an active-animation/GPU-frame speedup or a hardware performance claim.
