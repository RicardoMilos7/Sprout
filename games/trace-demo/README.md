# Light followed by rays, compared

Draws one room with every tier of shadows, reflections and bounced light, and measures how
far each is from a reference: whole paths of light, 2048 for each pixel.

![Raster, medium, high and the reference](results/still.png)

```sh
carrot run games/trace-demo --release --locked                      # all cases and tiers
carrot run games/trace-demo --release --locked -- --case walk --out pictures
carrot run games/trace-demo --release --locked -- --check --size 320x180
carrot run games/trace-demo --release --locked -- --check --software --size 192x108
```

`--check` needs no particular computer. It compares 2,000 rays with trying every triangle on
the processor, and the reference with the light that adds up in a closed box. It wants each tier closer to the reference than the one before, light that goes
out to leave, and the raster picture to be back once the tracer is gone. `--software` runs it
without a graphics card, as for every change of the engine.

## The tiers

| Name | What it does | In a game's settings |
| --- | --- | --- |
| `raster` | shadow maps, and the light of the sky everywhere | `off`, the usual one |
| `corners` | `raster` with darkened corners (SSAO) | |
| `low` | at half the size: soft sun shadows, light of the sky and one bounce | `low` |
| `medium` | `low` with one more bounce, and reflections | `medium` |
| `high` | the same with two more bounces, at full size | `high` |

A game chooses its tier under **File → Project settings… → Picture → Traced light**. Studio's
3D view shows the reference with **View → Reference picture**.

## How close, and what it costs

960 × 540 on a Radeon RX 7800 XT with Direct3D 12, after 91 frames. PSNR in dB: more is
closer. Then how much brighter the whole picture is, and the milliseconds of all GPU passes.
Each pass is in [results/rx7800xt.json](results/rx7800xt.json).

| | still | lamp | box | walk | dark | GPU ms |
| --- | --- | --- | --- | --- | --- | --- |
| `raster` | 20.8 dB, +2 % | 20.7 dB, +2 % | 21.1 dB, +3 % | 20.7 dB, +3 % | 18.5 dB, +41 % | 0.5 to 0.9 |
| `corners` | 20.9 dB, +2 % | 20.8 dB, +2 % | 21.2 dB, +2 % | 20.8 dB, +3 % | 18.8 dB, +40 % | 0.7 to 0.9 |
| `low` | 24.2 dB, −8 % | 24.1 dB, −8 % | 24.3 dB, −8 % | 24.0 dB, −8 % | 28.1 dB, −9 % | 1.5 to 2.4 |
| `medium` | 28.7 dB, −1 % | 28.3 dB, −2 % | 28.6 dB, −1 % | 29.0 dB, −1 % | 31.9 dB, −1 % | 2.8 to 3.9 |
| `high` | 30.6 dB, +1 % | 30.3 dB, +0 % | 30.6 dB, +1 % | 30.9 dB, +1 % | 33.9 dB, +2 % | 10.5 to 12.6 |

`still`: nothing moves. `lamp`: a lamp moves. `box`: a crate moves. `walk`: the camera moves.
`dark`: the sun has gone out, and a glowing strip lights the room. One value of `corners` in
`walk` (2.92 ms) is left out of the range: the card was busy with something else.

Most of the time goes into following rays: 0.5 ms in `low`, 1.8 ms in `medium` and 9 ms in
`high`. Drawing what they start from takes about 0.2 ms, the filters 0.2 to 0.8 ms.

Nothing is shown a frame later than without rays. What takes time is light that changes: it
settles over some frames. Twelve frames after the sun goes out, `medium` is within 1 % of the
right brightness and 28.9 dB from the reference (320 × 180).

Memory: 80 bytes for each traced pixel (10 MB in `low` and `medium`, 41 MB in `high` at
960 × 540), and the scene. Its buffers have a fixed size: 48 MB here, 14 MB at first in a
game, which grows when its scene does.

![The sun has gone out](results/dark.png)

## What it runs on

Rays are followed by ordinary shaders through a tree of boxes, so every card that draws 3D in
Sprout can do it. No tier uses ray tracing hardware: Carrot's `gpu` has no acceleration
structures or ray queries, and the C interface of wgpu-native 29 does not offer them either
([carrot#2184](https://github.com/RicardoMilos7/carrot/issues/2184)). Only
`packages/render_trace/src/rays.wgsl` and `TraceScene` know how a hit is found, so hardware
can take their place later.

Without room for the scene, after any error of the tracer and on a computer without a
graphics card, a game goes on with `raster`.

## Limits

- Sharp reflections are not finished: the mirror ball stays rough at its rim in every tier.
- What bends (characters) and what has cut-out holes is not in the traced scene. It still
  gets traced light. Sun shadows then come from the shadow map for the whole scene, or it
  would have none.
- Transparent things, pictures on cards and particles are lit as in `raster` and are not in
  reflections. Rays see pictures at 256 pixels a side at most, and no normal maps.
- The shadows of lamps stay shadow maps for the light that reaches a pixel directly.
- Traced light needs edges smoothed by `temporal`, which calms the rest of its noise. This
  page is measured without that.
- `high` is too slow for 60 frames a second at 1920 × 1080 on this card.
- Measured on Direct3D 12 with one card. On Vulkan `--check` runs with a software driver.
  Metal, WebGPU and phones have not been measured.
