# sprout_render_advanced

Advanced rendering algorithms and CPU/compute fallback foundations for Sprout
(M13/M15, issues #73, #74, #76, #77, #78). Zero `unsafe` code.

## Modules

- **`bvh` (#73)** — Capability-gated ray tracing backend selection
  (`RtCapabilities`, `RtBackend`, `select_rt_backend`), axis-aligned bounding
  boxes (`Aabb`), triangles, rays, and a flat cache-friendly top-down binned-SAH
  `Bvh` with exact Möller-Trumbore intersection, closest-hit queries, and
  shadow-ray (`trace_any_hit`) traversal.
- **`temporal` (#74, #78)** — Anti-aliasing modes (`AaMode`), Halton(2, 3)
  sub-pixel jitter (`halton_jitter`), hysteresis-stabilized
  `DynamicResController`, CPU reference `TemporalResolve` (YCoCg variance-clipped
  neighborhood rejection for ghosting control), and image quality metrics
  (`compute_mse`, `compute_psnr_db`).
- **`meshlets` (#76)** — Virtualized geometry meshlet packing
  (`MAX_MESHLET_VERTS = 64`, `MAX_MESHLET_TRIS = 124`), Morton-ordered spatial
  clustering, bounding spheres, conservative normal cone backface culling, and
  crack-free DAG LOD cut selection.
- **`gi` (#77)** — Scalable global illumination tier selection (`GiTier`) with
  documented frame-budget cost estimates and fallback ladder, nine-coefficient, three-band L2 RGB
  spherical harmonics (`ShCoeffs`), and trilinear `ProbeGrid` interpolation with
  temporally smoothed **caller-supplied** coefficient updates.

## Design Note: Virtualized Geometry

Traditional LOD swaps whole meshes, creating visible popping, large overdraw,
and rigid memory footprints. Sprout's virtualized geometry foundation splits
meshes into fixed-size clusters (`Meshlet`: at most 64 unique vertices and 124
triangles) ordered along a spatial Morton curve so each cluster is compact in
both position and normal space.

1. **Cluster bounds & culling**: Each meshlet stores a bounding sphere and a
   conservative normal cone `(axis, cutoff)` where `cutoff = sin(alpha)` and
   `alpha` is the maximum angular deviation from the average triangle normal.
   Backface culling checks the angle from the camera through the entire
   bounding sphere against the cone, guaranteeing zero false culls.
2. **Crack-free DAG cuts**: Meshlets are grouped into a simplification DAG where
   each level records its own geometric error (`lod_error`) and its parent
   group's error (`parent_error`). Selecting a cluster iff
   `self_error <= threshold < parent_error` guarantees a unique, crack-free cut
   across every root-to-leaf path.
3. **Hardware fallback**: On hardware without mesh shaders or indirect compute
   culling, the same cluster list renders through standard indexed raster draws
   using CPU-side sphere/cone culling.

## Design Note: Scalable Global Illumination

Global illumination must scale from mobile/web budgets to desktop hardware
ray tracing without forcing games onto a single high-end path.

| Tier | Selector budget (design estimate) | Intended technique | Lower tier |
| --- | --- | --- | --- |
| `Baked` | `0.2 ms` | Static lightmaps | — |
| `IrradianceProbes` | `0.8 ms` | Regular, trilinear L2 SH volume | `Baked` |
| `ScreenSpace` | `2.0 ms` | Screen-space indirect-light trace with temporal filtering | `IrradianceProbes` |
| `RayTraced` | `4.0 ms` | Ray-traced indirect light with denoising (`sprout_render_trace`) | `ScreenSpace` |

These are **policy inputs, not measured 1080p timings or declarations that every tier ships**. Selecting a tier does not synthesize the corresponding GPU feature. The authored diffuse probe path is wired into [the actual forward renderer](../render3d/README.md#diffuse-lighting-from-an-authored-probe-volume). The CPU helper can smooth new coefficients provided by an application or baker, but it does not calculate new bounces from moving objects. The regular grid has no per-cell visibility or specular representation. Screen-space *ambient occlusion* is available separately and is not screen-space *indirect light*.

The L2 basis has three bands and **nine RGB coefficients**. Irradiance is linear in those coefficients: the CPU interpolates the coefficients before convolution; the GPU interpolates signed per-probe polynomial evaluations before clamping. The real [matched-image timing record](../../games/mesh-demo/benchmarks/lavapipe-diffuse-probes.json) distinguishes the default hemisphere, one probe, and a 27-cell volume on software Vulkan at 256×192. Those results do not set a physical-device budget.

## Smooth edges

| | Use | Measured |
| --- | --- | --- |
| `GpuUpscaler` | frames shifted by parts of a pixel add up, drawn at 50 to 100 % of the shown size | [every way side by side](../../games/aa-demo/README.md) |
| `GpuSmoother` with `SmoothKind.Fxaa` or `.Smaa` | one or three passes over a finished picture, no history | same |
| `GpuTemporal` | the older resolve at one size, nearest history | [mesh-demo](../../games/mesh-demo/README.md) |

```carrot
// The renderer: Render3dConfig.hdr, motion and jitter on, set_auto_present(false).
let mut up = GpuUpscaler.new(&device, r.radiance().unwrap(), r.motion_texture().unwrap(), r.depth(), 1920, 1080)?
r.set_detail_bias((drawn_width as f32 / 1920.0).log2())?   // or textures get soft
// Each frame: shift the camera, draw, resolve, present.
let j = upscale_jitter(frame, drawn_width, 1920)
let _ = camera.set_jitter(j[0], j[1], drawn_width, drawn_height)
let view = UpscaleView { clip: camera.stable_clip(), previous_clip: camera.previous_clip(),
                         jitter: r.raster_jitter(&camera), exposure: r.exposure().exposure_scale() }
let picture = up.resolve(&device, &view, UpscaleTuning.default())?
r.present_to(&device, picture, &shown, 0x000000ff)?
```

Give every `DrawInstance` its `previous_world`, or moving things blur. Call `reset()` when
the camera jumps, and `connect` after `ForwardRenderer.resize`: the history stays, so
`DynamicResController` can change the drawn size at any frame. A missing or wrong history
costs smoothness, not correctness. Characters that bend have only the motion of the whole object.

## GPU temporal resolve

`GpuTemporal` runs the 1:1 temporal resolve through the official `gpu` package. Create it from a `ForwardRenderer` with motion enabled after both have been sized; use the same device for the entire frame.

```carrot
let mut temporal = GpuTemporal.new(&device, renderer.output(), renderer.motion_texture().unwrap(), renderer.depth())?
// After drawing each frame:
let resolved = temporal.resolve(&device, TemporalResolve.new(0.10, 1.25))?
// Sample or present 'resolved' directly. On a camera cut: temporal.reset().
```

The pass retains two color histories, a 24-bit normalized depth history, and its bind groups. No color, motion or depth is read back to the CPU in normal use. It reprojects using the renderer's signed motion, clips color history to the current linear-light 3×3 YCoCg variance box, then resolves into display-encoded RGBA8. Given a `Render3dConfig.hdr` renderer's RGBA16F `radiance()`, it keeps a linear RGBA16F history instead, so light brighter than white survives for `present`; pass the display multiplier as `exposure` so that clipping weighs what the viewer sees. Motion outside the frame, invalid flow, transparency and disocclusion reject history. `depth_delta` is a tolerance in normalized device depth, **not** world units. The first draw and the first after `reset()` return current color unchanged. After source target replacement/resize, create a new pass so it cannot reuse incompatible history. Reprojection currently uses nearest history; this is temporal antialiasing at one resolution, not a vendor upscaler, TSR or frame generation.

Run [the real imported-mesh GPU oracle](../../games/mesh-demo/README.md) to check color/depth/motion wiring, linear-light CPU/GPU agreement, and rejection behavior.

For subpixel anti-aliasing, enable `jitter_enabled` on your 3D configuration, call `camera.set_jitter(x_px, y_px, width, height)` with a different Halton sample each frame, then pass `renderer.raster_jitter(&camera)` as the fourth argument to `resolve` (after e.g. `0.01` for depth tolerance). Stable object/camera motion and the change in raster jitter are applied separately. A stationary object has zero motion even as its raster coverage moves.
