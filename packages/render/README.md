# sprout_render

Common GPU building blocks for an engine pass graph. Game code which only needs a camera and sprites should start with [sprout_render2d](../render2d/README.md). Neither package opens an editor or creates an OS window.

## A graph is not a GPU framebuffer

1. Register logical targets with `RenderGraph.target(name)`. An imported target (e.g. an asset atlas) passes `external: true`. Each produced target has exactly one writer. To read a previous stage while writing a later one, give the two stages distinct targets.
2. Register each pass with its read set and output. `compile()` derives a topological execution order even if the consumer was registered first. Ready ties follow registration order. A missing input, second writer, self-feedback or dependency cycle is an error before drawing; a cycle names its path.
3. Cache the resulting `GraphPlan`. Dispatch the actual pass code from `plan.step(i)`. A declaration records dependencies: it does **not** invent a shader, allocate textures or submit the application’s passes.
4. Rent physical textures from a `TargetPool` for one device. `release` a lease after finishing its use. A matching idle extent can be reused without recreating the GPU object. A former lease never gives access to a new renter, even after resize or `reset`. `resident_bytes()` counts known RGBA8 payload, not driver allocations.

[Executable example](../../games/sprites-demo/src/shared.ct): a producer draws a green material and a consumer samples it into another target. The test checks the actual result even though the consumer was registered first.

## Shader edits, overlays and profiling

- `Material.new(&mut device, wgsl, &config)` validates a real GPU pipeline. `material.reload(...)` checks the replacement before changing the pipeline/revision; a bad edit leaves the previous frame renderable. Call at an asset-reload boundary, not mid-frame. It does not poll the filesystem. Use `pipeline()` for custom bindings.
- `DebugLines.new(&device, capacity)`: accumulate target-pixel line segments or four-sided outlines (e.g. projected entity bounds). `append` uses load/store and premultiplied GPU blending rather than erasing the scene. The full queue draws as one instanced pass, reusing already uploaded segments. No hidden depth modification. It is an overlay, not a 3D depth-tested line pass.
- `FrameTimes` stores a bounded history for CPU or completion-fenced timings. Record into **different** histories for prepare/submit/completed-frame. `report(budget_us)` returns nearest-rank p50/p95/p99, worst and late count without replacing a sample. Reading a report sorts pre-reserved scratch.
- For actual pass time, request `Features.timestamp_query` only if the adapter advertises it, then use `PassTimer.measure` (material) or `measure_with` (custom commands). The latter hands the callback the borrowed `RenderPass`, so the end timestamp includes its draws. The returned duration is nanoseconds measured by GPU queries; its readback waits, so use it in a diagnostic, not synchronously on every game frame. Unsupported timestamps are unavailable, never estimated from the CPU clock.

## Device and surface lifetime

On loss, release scene-local resources, `pool.reset()`, call the official `device.recreate()`, and recreate materials, bind groups, debug buffers, atlases and surface resources. Keep CPU asset descriptions and geometry separately. The [GPU oracle](../../games/sprites-demo/src/shared.ct) voluntarily reopens a device, invalidates a prior pool lease, rebuilds and checks pixels on the **new** device. This is not a forced driver crash or a physical monitor test.

```sh
carrot test packages/render --locked
carrot run games/sprites-demo --release --locked
```

The GPU run needs the official [pinned provider](../../spikes/viewport/README.md). See the [100k-sprite protocol and measured costs](../../games/sprites-demo/README.md) for what has and has not met the performance target.

**Browser material edits:** do not call the blocking native validation path from a Wasm main-thread callback. Start `Material.begin_browser(&mut device, source, &config)`, yield to the host's `app.waitTask(pending.ticket_id())`, then `pending.poll()`. Pending means keep the old material; a validation error also leaves it usable. On a successful new material call `current.install(candidate)` at an asset boundary. Discard out-of-order edits if a newer request superseded them. The [browser oracle](../../games/sprites-web/README.md) checks that an invalid edit does not displace a valid pipeline by rendering and sampling the previous material.
