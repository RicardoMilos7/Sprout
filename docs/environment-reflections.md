# Metal without traced light (#182)

Metallic surfaces in raster rendering now receive directional environment
specular rather than half-strength diffuse sky light. A project can supply
an equirectangular panorama with existing `ForwardRenderer.set_sky_panorama`,
which also lights its metal surfaces, or independently with
`set_reflection_panorama`. The latter need not draw the sky. Supply an
sRGB mip chain generated in linear light to approximate roughness blur.
Longitude repeats, latitude clamps, and RGB texels are decoded before
interpolation. Hiding the background leaves environment lighting intact;
`clear_reflection_panorama` removes the image. Explicit procedural sky
selection clears a previous panorama.

Without an image, directional sky radiance is mixed towards its mean as
roughness increases. Authored L2 probe volumes provide a local, band-limited
directional approximation (constant irradiance / π is exact). No sharp
local-object reflections or full GGX importance prefiltering are claimed.
The explicit image wins over SH for this fallback; traced reflection, when
valid, still takes precedence over both. Direct lighting and material
emissive terms are unchanged. Dielectric-only scenes retain their existing
ambient path. One extra sampled texture and a 16-byte uniform are shared
across the whole scene; updating light bins or probes rebinds them without
losing the environment.

```sh
SPROUT_REFLECTION_ONLY=1 carrot run games/mesh-demo --locked --release -j1
```

With pinned Carrot 21d84931de7f/LLVM 23.1.9, Linux x86_64 Vulkan llvmpipe,
the same production reflection/probe demo modules ran in a small standalone
native harness: a 64×64 opaque mirror distinguishes the red/green hemispheres,
a rough surface samples the blue diagnostic mip, exact image parity across
light-bin and probe changes, clear returns byte-for-byte to the dark image,
and analytic fallback lights the surface. 11 × 4096 GPU-vs-independent CPU
SH diffuse/reflection samples (including 65% and 100% metal) were within
one output code. The exact mesh-demo source check and render3d strict lint
passed. Full native Studio/reference hardware, multi-volume authoring and
wall leak/bake qualification are not yet established.
