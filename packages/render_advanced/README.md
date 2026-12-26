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
  documented frame-budget cost estimates and fallback ladder, 9-band L2 RGB
  spherical harmonics (`ShCoeffs`), and trilinear `ProbeGrid` interpolation with
  temporally smoothed dynamic bounce updates.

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

| Tier | Typical Cost (1080p) | Technique | Fallback |
| --- | --- | --- | --- |
| `Baked` | `0.2 ms` | Static lightmaps only | — |
| `IrradianceProbes` | `0.8 ms` | 3D trilinear L2 SH `ProbeGrid` with amortized bounce updates | `Baked` |
| `ScreenSpace` | `2.0 ms` | Half-res screen-space GI trace with temporal filter | `IrradianceProbes` |
| `RayTraced` | `4.0 ms` | Hardware ray-traced diffuse GI with spatiotemporal denoiser | `ScreenSpace` |

Diffuse irradiance is represented using orthonormal 9-band L2 RGB spherical
harmonics (Ramamoorthi & Hanrahan 2001). Because irradiance evaluation is linear
in the SH coefficients, `ProbeGrid.sample_irradiance` trilinearly interpolates
probe coefficients before evaluating against the surface normal. Moving lights
and dynamic geometry feed incremental bounce updates blended with temporal
hysteresis to avoid popping and flicker.
