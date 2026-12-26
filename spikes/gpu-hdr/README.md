# GPU HDR attachment: control and issue-ready residual repro

Tracked upstream as [Carrot #2130](https://github.com/RicardoMilos7/carrot/issues/2130).

**Environment:** Carrot 0.12.1 dev, commit `857d02a0e024878bbed5e9980da79ab6d0d890e8`; official `gpu` pinned by the standalone lock; Linux x86-64, wgpu-native v29.0.1.1 + Vulkan llvmpipe (Mesa 25.0.7). This is a narrow residual of [Carrot #1712](https://github.com/RicardoMilos7/carrot/issues/1712), not a claim that its entire API is absent. [Sprout Stage A #42](https://github.com/RicardoMilos7/Sprout/issues/42) needs a true linear radiance intermediate.

With Carrot on PATH and its native GPU provider installed:

```sh
python spikes/gpu-hdr/probe.py
# On a newer pin that adds the format:
python spikes/gpu-hdr/probe.py --expect-supported
```

The positive control renders linear `(0.25, 2, 4, 1)` to a one-pixel **RGBA8** attachment. A second real GPU pass loads that texture and computes `x / (1 + x)`, then the test reads only the ordinary RGBA8 output:

```text
tone-mapped sample = 51,128,128,255
```

The two 128s are correct for UNORM: 2 and 4 were clamped to 1 in the first attachment. The probe then copies the identical package and changes **one** expression to `TextureFormat.Rgba16Float`. The current public `gpu.TextureFormat` exposes only RGBA8, BGRA8, Depth24Plus and Depth24PlusStencil8. Actual check result:

```text
error[E0002]: `gpu.drawing.TextureFormat` has no variant `Rgba16Float`
```

**Expected:** represent a sampleable, renderable `rgba16float` 2-D texture; use the same format as a color render pipeline target; write values greater than 1.0; sample it from a later pass and tone-map to RGBA8 without readback or a private backend. This exact example should yield **51,170,204,255** (±1 rounding). Native and browser encoding/pipeline descriptors should map to the real format, preserve usage validation and reject unsupported provider combinations explicitly. This example does not need CPU float readback, storage access, linear filtering, or extra device features such as shader-f16. The GPU executes f32 shader arithmetic; only the attachment storage is half precision.

The production engine's portable path already lights in linear f32 and tone-maps *before* writing RGBA8. That's valid for display but cannot preserve highlights for later HDR bloom or exposure; do not relabel it HDR.
