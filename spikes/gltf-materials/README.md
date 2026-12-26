# Upstream reproduction: retain glTF primitive attributes and material resources

Tracked upstream as [Carrot #2129](https://github.com/RicardoMilos7/carrot/issues/2129).

With Carrot 0.12.1 dev, commit `857d02a0e024878bbed5e9980da79ab6d0d890e8`, official `gltf` package, Linux x86-64:

```sh
python3 spikes/gltf-materials/src/fixtures/make.py  # optional, reproduces both original CC0 GLBs
carrot run spikes/gltf-materials --locked
```

Actual result:

```text
plain official GLB result: 1 triangle, b.x=1 baseColor.r=1
rich official GLB rejected: invalid or unsupported glTF: JSON schema or unsupported fields
```

Both valid glTF 2.0 containers describe the same single triangle, material factor, node and world positions. The 1,144-byte rich variant adds three +Y normals, three float UVs, an embedded 2×2 RGBA PNG via bufferView, a nearest/clamp sampler and a material base-color texture. No remote URI, extensions, skinning, animation, or compressed buffers are involved. The position-only 524-byte control succeeds. `gltf.Scene` publicly exposes only `triangles`; `gltf.Triangle` only positions `a,b,c` and one constant `color`.

**Expected public capability:** a new bounded richer loader/result (legacy `load` may remain unchanged) exposing per-primitive material IDs, source-vertex correspondence/indices, optional NORMAL and TEXCOORD_n, scalar PBR factors/mode, texture/sampler metadata and local embedded image bytes. Preserve existing URI, node, count and buffer bounds; missing optional attributes should use explicit defaults. Return geometry in a consistent local/world coordinate system with the normal transform or already transformed normals. The engine can then use official `images` to decode and its own GPU package to upload. A design exposing separate typed meshes and node transforms also works.

**Engine impact:** SMH1 is intentionally position/base-color only. Sprout can render authored normals/UVs/textures once supplied, but cannot truthfully recover them from that flattened official result. Do not silently drop them or implement a second private glTF geometry parser to make the hardware demo appear to pass. When the pin updates, rerun these immutable inputs and replace the probe with explicit positive value/index/material checks before enabling automatic import.
