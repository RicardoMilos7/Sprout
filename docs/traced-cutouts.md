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
implemented. Blended materials are intentionally omitted as opaque ray
blockers; transmissive reflection and particles in reflections are
separate unfinished work. Ray triangle records gain one 16-byte alpha lane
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
passed. Full native Player/Studio, animated and procedural geometry
updates, transparent reflections, physical reference GPU timing and
sharp rim comparison are not yet qualified.
