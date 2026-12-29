# Bounced light, compared

Draws one room with every tier of shadows, reflections and bounced light, and measures how
far each is from a reference: whole paths of light, 2048 for each pixel.

![Raster, probes, screen, low, medium and the reference](results/still.png)

```sh
carrot run games/trace-demo --release --locked                      # all cases and tiers
carrot run games/trace-demo --release --locked -- --case walk --out pictures
carrot run games/trace-demo --release --locked -- --tier probes --game   # probes as in a game
carrot run games/trace-demo --release --locked -- --check --size 320x180
carrot run games/trace-demo --release --locked -- --check --software --size 192x108
```

`--check` needs no particular computer. It compares 2,000 rays with trying every triangle on
the processor, and the reference with the light that adds up in a closed box. It wants each ray tier closer to the reference than the one before, light that goes
out to leave, a cell to stay dark beside a sunny room, every tier to take over when the one above it
fails, baked light to survive saving, and the raster picture to be back once the tracer is gone. `--software` runs it
without a graphics card, as for every change of the engine.

## The tiers

| Name | What it does | In a game's settings |
| --- | --- | --- |
| `raster` | shadow maps, and the light of the sky everywhere | `off`, the usual one |
| `corners` | `raster` with darkened corners (SSAO) | |
| `baked` | probes about a metre apart, filled in the first frame and never again | |
| `probes` | the same probes, kept up to date by 96 rays each a frame | `probes` |
| `screen` | what the last picture shows, and the probes for the rest | `screen` |
| `low` | rays at half the size: soft sun shadows and one bounce, then the probes; blurred reflections from the probes | `low` |
| `medium` | `low` with one more bounce, and reflections | `medium` |
| `high` | the same with two more bounces, at full size | `high` |

What is behind each is in the
[design note](../../packages/render_trace/README.md#design-note-indirect-light-in-tiers). A tier that fails
hands over to the next lower one.

A game chooses its tier under **File → Project settings… → Picture → Traced light**. Studio's
3D view shows the reference with **View → Reference picture**.

## How close, and what it costs

960 × 540 on a Radeon RX 7800 XT with Direct3D 12, after 91 frames. PSNR in dB: more is
closer. Then how much brighter the whole picture is, the milliseconds of all GPU passes and the
memory of the tier, without that of the scene. Each pass is in
[results/rx7800xt.json](results/rx7800xt.json).

| | still | lamp | box | walk | dark | cell | GPU ms | MB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `raster` | 20.8 dB, +2 % | 20.7 dB, +2 % | 21.1 dB, +3 % | 20.7 dB, +3 % | 18.5 dB, +41 % | 11.6 dB, +513 % | 0.5 to 0.9 | 0 |
| `corners` | 20.9 dB, +2 % | 20.8 dB, +2 % | 21.2 dB, +2 % | 20.8 dB, +3 % | 18.8 dB, +40 % | 11.8 dB, +504 % | 0.7 to 1.0 | 0 |
| `baked` | 28.3 dB, +3 % | 27.3 dB, +3 % | 28.7 dB, +3 % | 27.8 dB, +4 % | 18.5 dB, +46 % | 38.5 dB, +18 % | 1.0 to 1.9 | 2 |
| `probes` | 28.4 dB, +3 % | 28.5 dB, +3 % | 28.8 dB, +3 % | 27.7 dB, +4 % | 31.4 dB, +4 % | 40.2 dB, +15 % | 1.2 to 1.8 | 2 |
| `screen` | 28.5 dB, +4 % | 28.7 dB, +4 % | 28.3 dB, +4 % | 27.8 dB, +5 % | 29.8 dB, +9 % | 38.3 dB, +20 % | 1.5 to 2.0 | 12 |
| `low` | 28.5 dB, +4 % | 28.6 dB, +3 % | 28.6 dB, +4 % | 27.6 dB, +4 % | 31.4 dB, +8 % | 40.4 dB, +14 % | 2.0 to 2.5 | 12 |
| `medium` | 29.6 dB, +3 % | 29.7 dB, +2 % | 29.5 dB, +3 % | 29.6 dB, +3 % | 32.9 dB, +6 % | 42.2 dB, +12 % | 3.2 to 3.9 | 12 |
| `high` | 30.6 dB, +2 % | 30.6 dB, +2 % | 30.6 dB, +2 % | 30.6 dB, +3 % | 34.2 dB, +6 % | 43.5 dB, +10 % | 11.3 to 13.0 | 42 |

`still`: nothing moves. `lamp`: a lamp moves. `box`: a crate moves. `walk`: the camera moves.
`dark`: the sun went out 30 frames ago, and a glowing strip lights the room. `cell`: see below.

`probes` look much better than `raster` for less than a millisecond. The dearer tiers mostly add
shadows and reflections: the numbers of `screen` are no better than those of `probes`, but the
mirror ball shows more of the room.

At 1920 × 1080 the tiers add this to a frame, with 0.5 ms for the normals they all need: `baked`
1.6 ms, `probes` 2.0 ms, `screen` 2.5 ms, `low` 4.6 ms and `medium` 8.8 ms.

A game does not know its rooms. Its probes are 1.5 m apart, 36 × 15 × 36 m around the camera, and
a quarter of them has its turn in each frame. They cost more and fit less well:

| | still | dark | cell | GPU ms | MB |
| --- | --- | --- | --- | --- | --- |
| `raster` | 20.8 dB, +2 % | 18.5 dB, +41 % | 11.6 dB, +513 % | 0.6 to 0.8 | 0 |
| `corners` | 20.9 dB, +2 % | 18.8 dB, +40 % | 11.8 dB, +504 % | 0.8 to 0.9 | 0 |
| `probes` | 26.5 dB, +5 % | 27.6 dB, +12 % | 33.6 dB, +29 % | 1.7 to 1.9 | 52 |
| `screen` | 27.7 dB, +5 % | 27.6 dB, +14 % | 34.8 dB, +30 % | 2.0 to 2.1 | 61 |
| `low` | 28.3 dB, +4 % | 29.3 dB, +12 % | 34.6 dB, +27 % | 2.4 to 2.6 | 61 |
| `medium` | 29.5 dB, +3 % | 31.8 dB, +8 % | 36.5 dB, +24 % | 3.7 to 3.8 | 61 |
| `high` | 30.5 dB, +3 % | 33.8 dB, +6 % | 38.3 dB, +19 % | 11.6 to 13.0 | 91 |

The scene for the rays takes 48 MB here, and 14 MB at first in a game, which grows when its scene
does.

## When the light changes

Frames after the sun went out. `raster` does not react at all: its bounced light is the sky.

| | 1 | 4 | 12 | 30 |
| --- | --- | --- | --- | --- |
| `raster` | 18.5 dB, +41 % | 18.5 dB, +41 % | 18.5 dB, +41 % | 18.5 dB, +41 % |
| `corners` | 18.8 dB, +40 % | 18.8 dB, +40 % | 18.8 dB, +40 % | 18.8 dB, +40 % |
| `baked` | 18.5 dB, +46 % | 18.5 dB, +46 % | 18.5 dB, +46 % | 18.5 dB, +46 % |
| `probes` | 18.9 dB, +44 % | 24.7 dB, +20 % | 29.8 dB, +8 % | 31.4 dB, +4 % |
| `screen` | 18.3 dB, +49 % | 21.9 dB, +32 % | 26.4 dB, +18 % | 29.8 dB, +9 % |
| `low` | 19.9 dB, +40 % | 23.7 dB, +26 % | 27.5 dB, +16 % | 31.4 dB, +8 % |
| `medium` | 22.1 dB, +31 % | 25.5 dB, +22 % | 29.1 dB, +13 % | 32.9 dB, +6 % |
| `high` | 22.8 dB, +29 % | 26.6 dB, +20 % | 30.1 dB, +12 % | 34.2 dB, +6 % |

Direct light and its shadows are never late. Bounced light is: half of the difference is gone after
4 to 8 frames, and most after 12 to 30 (0.2 to 0.5 s). With the probes of a game it takes about twice as long.
`baked` light stays as it was.

![The sun has gone out: raster, probes, medium and the reference](results/dark.png)

## Light that leaks

`cell` is a closed room with one weak lamp, behind a wall of 10 cm from the sunny one. `raster`
lights it with the sky, 6 times as bright as it should be. Probes a metre apart leak a little
(+15 %), those of a game twice as much (+29 %). The rays end in the probes and bring some of that
along: `high` is 10 % too bright. Without probes at their ends it was 13 % too dark, as three bounces
are not enough in a closed room.

![A closed cell: raster, probes, medium and the reference](results/cell.png)

## What it runs on

Rays are followed by ordinary shaders through a tree of boxes, so every card that draws 3D in
Sprout can do it. No tier uses ray tracing hardware: Carrot's `gpu` has no acceleration
structures or ray queries, and the C interface of wgpu-native 29 does not offer them either
([carrot#2184](https://github.com/RicardoMilos7/carrot/issues/2184)). Only
`packages/render_trace/src/rays.wgsl` and `TraceScene` know how a hit is found, so hardware
can take their place later.

After an error a game goes on with the next lower tier. Without room for the scene, and on a
computer without a graphics card, it goes on with `raster`.

## Limits

- Sharp reflections are not finished: the mirror ball stays rough at its rim in every tier, and
  `probes`, `baked` and `low` only show a blurred room in it.
- Walls thinner than the distance between probes can leak when no probe is on their dark side.
- Outside of the probes, light that no ray finds is the light of the sky, also indoors.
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
