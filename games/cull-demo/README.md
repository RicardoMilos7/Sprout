# GPU-driven frustum culling

This original 128 × 128 scene contains 10,003 triangles with rotated, mirrored and nonuniform transforms, two interleaved opaque/cutout materials, and distinct motion history. A real WebGPU provider draws the same scene twice: once with the CPU's independent oriented-box frustum and stable sort, once using GPU-computed indirect arguments. Neither rendered image is synthesized by the test.

```sh
carrot run games/cull-demo --release --locked
SPROUT_CULL_BENCH=cpu carrot run games/cull-demo --release --locked
SPROUT_CULL_BENCH=gpu carrot run games/cull-demo --release --locked
```

For resident, opaque or cutout scenes, build one `GpuCullPipeline.new(&device)`, call `renderer.prepare_gpu(&device, &pipeline, instances)` after a scene change, and `renderer.draw_gpu(&device, &pipeline, &camera, clear)` each frame. It reuses the actual forward, SSAO depth, material sampling and motion passes; it neither culls the world shadow-caster list nor silently unsorts blended materials. For transparent scenes use the immediate, depth-sorted queue. For a fixed camera `prepare`/`draw_prepared` is an alternative. Replacing a mesh or changing a material's alpha mode invalidates GPU commands. Other edits to scene geometry/instances must call `prepare_gpu` again. The previous good scene survives invalid upload input.

**Algorithm and bounds.** Sort by mesh, material and original submission once. Each bucket uploads immutable 176-byte candidates (current and previous matrices, material metadata, local bounds). Three compute dispatches classify oriented bounds and rank visible rows within 64-row groups, prefix-sum group totals and generate a core 16-byte indirect command, then stably scatter Stage A's 144-byte rows. Different buckets draw separately from first instance zero (no optional indirect-first-instance feature). Queue order separates compute and render; there is no CPU readback in the frame path. Uncertain f32 boundaries and extreme domains stay visible. A slightly larger conservative visible count is correct when no pixels differ or required rows disappear. The CPU reference remains available on every existing supported path.

One scene has at most 65,536 submitted rows and 256 mesh/material buckets, further bounded by adapter limits. Storage accounting separates immutable candidates, output rows and scratch (four bytes per rank, four per group offset, 16 indirect bytes per bucket and one 96-byte view). This example allocates 1,760,528 + 1,440,432 + 40,772 = 3,241,732 GPU buffer bytes; driver objects, meshes, attachments and temporary staging for diagnostics are separate. No per-frame instance matrix upload.

**What is checked.** Every retained row's matrix, previous pose, material metadata and stable relative order are read from the actual output. No CPU-visible candidate may disappear, and for this fixture a 0.02-unit OBB expansion bounds any conservative extras. Compare every output pixel and motion pixel, not just totals; independently count red and green footprints. Check moving, dense, jittered, empty and invalid-input states. Optional readbacks `read_gpu_visibility`/`read_gpu_instance_words` intentionally synchronize and must not be used for normal drawing. No physical 1080p/frame-budget claim; see #50 for the full gate.
