# Standard cutouts in traced light (#181)

A standard masked material now participates in both ray traversal paths:
the shader BVH tests the candidate before accepting it, and the ray-query
path confirms non-opaque candidates only after testing their coverage.
Opaque-only scenes retain their opaque hardware fast path. Shared mesh
instances may use different material rules. Coverage combines base alpha
with **barycentric per-corner alpha** and image alpha using the authored
nearest/bilinear and U/V wrap modes. UVs are existing half-float ray
coordinates and sampling uses level zero. The same color texel rules now
apply to reflected surfaces. Ray textures may be up to 1024 px per side
(previously 256); the World still bounds its texture budget and a mask
whose texture cannot be represented is not knowingly accepted as opaque.

The shared Player/Studio traced scene includes ordinary file-textured
cutouts and keeps traced sun shadows when every required caster is known.
Custom WGSL coverage and dynamic-made image alpha still use the raster
shadow fallback; arbitrary project shader execution in a ray is not
implemented. Blended materials are intentionally omitted as opaque shadow and binary
visibility blockers; ordinary translucent surfaces now participate in
secondary light paths as described below. Refraction and GPU particles in
reflections remain separate unfinished work. Ray triangle records gain one 16-byte alpha lane
(80 bytes versus 64); material records gain 16 bytes (64 versus 48).

```sh
carrot run packages/render_trace --example cutout_rays --locked --release -j1
SPROUT_FORCE_SOFTWARE_RAYS=1 carrot run packages/render_trace --example cutout_rays --locked --release -j1
```

Actual Linux x86_64 Vulkan llvmpipe with pinned Carrot 21d84931de7f/LLVM
23.1.9: nine candidate/nearest/any-hit assertions passed with the real
ray-query API enabled and also with the explicit shader BVH fallback.
The ray-query API on this software adapter is **not physical ray hardware**.
The actual reference path tracer (16 paths, 0 bounces) compared against an
equivalent emissive raster scene: 2,912 interior pixels within one output
code, first fenced reference draw 3.580 s on the ray-query software lane.
Naga 31.0.1 independently parsed and validated both candidate shaders.
Exact render_trace all-target check/strict lint and Player test source check
passed. Full native Player/Studio, physical reference GPU timing and
sharp rim comparison are not yet qualified.

## Moving ray geometry

`TraceScene.update_corners` replaces a same-size triangle stream in its
reserved shape slot, rebuilds that shape's lower BVH or BLAS, and requires
`place` to rebuild the enclosing tree. Invalid geometry is rejected before
upload. Built-in procedural mesh edits now mirror the exact changed expanded
triangle ranges into the same shared Player/Studio ledger; skinned and
morphed meshes mirror the current pose on the CPU without GPU readback.
The ordinary raster pose remains GPU-deformed. Geometry versions avoid
rebuilding unchanged poses; topology-size changes allocate a replacement
slot and use the existing bounded scene refresh strategy.

```sh
carrot run packages/render_trace --example dynamic_rays --locked --release -j1
SPROUT_FORCE_SOFTWARE_RAYS=1 carrot run packages/render_trace --example dynamic_rays --locked --release -j1
carrot run games/skin-demo --locked --release -j1
```

On the same Vulkan llvmpipe adapter, twelve successive 512-triangle updates
checked moving nearest hits and preserved exact triangle capacity and
reported storage. After two warm-up updates, fenced update+place median/max
was 458/534 µs for the ray-query API (41,280 bytes), and 877/984 µs for the
explicit software BVH (74,176 bytes). The cutout reference oracle on that
software BVH also passed 2,912 interior pixels within one code, 5.647 s
for the first fenced 16-path draw. The native skin-demo compared the CPU
trace corner mirror to all twelve GPU stream values of three corners in
all ten valid poses, tolerance 2e-5, including morph and nonuniform scale.

These are software adapter/component results, not a fully mounted traced
Player or a physical GPU budget. Animated CPU mirroring and lower-tree
rebuild cost can grow with the number of unique poses/triangles. GPU-only
ray deformation is not claimed.

### Opt-in acceleration-structure updates

Keep ordinary `TraceScene.new(device, limits)` on the full-rebuild policy.
For a measured target you can instead construct a scene with
`TraceScene.new(device, limits, ShapeUpdates.PreferUpdate)`. On the ray-query
path, the first same-size geometry change promotes just that mesh to a
retained vertex-only GPU buffer and an update-capable BLAS. Later edits
reuse the same storage and acceleration object; a synchronously refused
update falls back to a full build. Actual refit versus rebuild is the
provider's decision; the software traversal ignores this preference.
`memory()` includes the additional known GPU buffer (36 bytes per triangle),
not opaque driver-owned acceleration storage. Static geometry retains no
additional GPU vertex data. Both paths publish the active top-level place
count only after their updates succeed, so an invalid placement does not
trace a mismatched tree/record combination. A valid retry restores it.

```sh
SPROUT_PREFER_BLAS_UPDATE=1 carrot run packages/render_trace --example dynamic_rays --locked --release -j1
```

A single pinned release binary exercised the 512-triangle, 12-edit workload
in four full-rebuild / four update-preferred processes (ABBA twice), each
with ten measured fenced updates. All nearest hit, capacity, memory and
singular-placement rejection/recovery assertions passed. On Vulkan llvmpipe
the median of the process medians was 683 µs (rebuild) versus 455 µs
(update-preferred), with worst measured update 1,994 versus 1,450 µs, and
known GPU storage 41,280 versus 59,712 bytes. Three of four paired medians
were lower; earlier software runs showed mixed or slower results. Explicit
software BVH runs passed both policy settings with identical memory
(74,176 bytes). This is not a robust cross-driver finding or physical ray
hardware qualification: the default remains rebuild and no guaranteed
speedup or actual driver refit is claimed.


## Ordinary translucent surfaces in secondary light paths

Standard blended PBR materials (including CPU-readable base alpha textures
and barycentric vertex alpha) now participate in path-traced secondary rays,
including the real-time reflection path. Each candidate independently
samples its coverage using a ray seed, stable instance ID and canonical
triangle ID. A rejected candidate transmits to the next intersection; the
expected result matches ordinary alpha composition. This adds no buffer
stride or per-ray layer allocation. Primary/reference paths also use this
sampling; binary shadow and ray-cast queries still ignore blended surfaces.
Opaque/cutout-only scenes retain their existing random streams and traversal.

The shared native Player/Studio ledger installs ordinary casters first and
then eligible blended meshes, without requiring unknown custom coverage or
GPU-only particle geometry for the full sun-shadow path. Blends with unknown
coverage or exhausted optional budgets are omitted. Physical glass refraction,
transparent-media absorption, denoiser rim quality and GPU particles are not
implemented by this ordinary alpha technique. Probe occlusion deliberately
retains its opaque/masked visibility rule.

```sh
carrot run packages/render_trace --example blended_mirror --locked --release -j1
SPROUT_FORCE_SOFTWARE_RAYS=1 carrot run packages/render_trace --example blended_mirror --locked --release -j1
```

The tracked example uses an actual tilted mirror: the translucent red and
opaque blue emitters sit outside the primary camera frustum, so their light
must arrive along the secondary reflected ray. At alpha 0.5, 144 interior
pixels with 64 paths per pixel are compared to an independently authored
opaque half-red/half-blue emitter. Alpha 0 and 1 verify transmission and
coverage endpoints, and binary shadow queries remain unblocked. On Linux
x86-64 Vulkan llvmpipe with ray-query API the pixel averages were red/blue
141.71/142.26 versus oracle 142.01/142.01, transparent blue 175 and opaque
red 175; first fenced 64-path render 4.682 s. This is a real software-adapter
secondary path oracle, not full Player/Studio or physical GPU qualification.
