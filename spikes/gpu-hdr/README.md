# GPU HDR attachment check

[Carrot #2130](https://github.com/RicardoMilos7/carrot/issues/2130) is resolved: the pinned `gpu` package has a
renderable, sampleable `TextureFormat.Rgba16Float`. The probe draws linear `(0.25, 2, 4, 1)` to a one-pixel attachment.
A second GPU pass computes `x / (1 + x)`, and only the final RGBA8 pixel is read back.

```sh
python spikes/gpu-hdr/probe.py --expect-supported
```

| First attachment | Result | Meaning |
| --- | --- | --- |
| RGBA8 (control) | 51,128,128,255 | 2 and 4 were clamped to 1 |
| RGBA16F | **51,170,204,255** | values above 1 survive |

Measured on Windows 11, AMD Radeon RX 7800 XT, DirectX 12, Carrot `548149280f38`. RGBA16F is a render attachment and a
sampled texture only: it cannot be copied, read back, multisampled or used as storage.
[sprout_render3d](../../packages/render3d/README.md) builds its HDR path on it.
