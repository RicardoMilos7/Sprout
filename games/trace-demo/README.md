# Bounced light, compared

Draws one room with every tier of shadows, reflections and bounced light, and measures how
far each is from a reference: whole paths of light, 2048 for each pixel.

![Raster, probes, screen, low, medium and the reference](results/still.png)

```sh
carrot run games/trace-demo --release --locked                      # all cases and tiers
carrot run games/trace-demo --release --locked -- --case walk --out pictures
carrot run games/trace-demo --release --locked -- --tier probes --game   # probes as in a game
carrot run games/trace-demo --release --locked -- --check --size 320x180
carrot run games/trace-demo --release --locked -- --walk             # without hardware for rays
carrot run games/trace-demo --release --locked -- --vulkan           # instead of Direct3D 12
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
closer. Then how much brighter the whole picture is, the milliseconds of all GPU passes with the
card's hardware for rays and with rays by shaders (`--walk`), and the memory of the tier, without
that of the scene. The picture is the same both ways: no number differs by more than 0.1 dB in this
table, and by 0.2 dB in the next. Each pass is in [results/rx7800xt.json](results/rx7800xt.json).

| | still | lamp | box | walk | dark | cell | GPU ms, hardware | GPU ms, shaders | MB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `raster` | 20.8 dB, 0 % | 20.6 dB, 0 % | 21.1 dB, 0 % | 20.7 dB, +1 % | 18.8 dB, +38 % | 11.6 dB, +494 % | 0.5 to 0.6 | 0.6 | 0 |
| `corners` | 20.8 dB, 0 % | 20.7 dB, 0 % | 21.1 dB, 0 % | 20.8 dB, 0 % | 19.0 dB, +36 % | 11.8 dB, +485 % | 0.7 to 0.8 | 0.6 to 0.9 | 0 |
| `baked` | 28.7 dB, +1 % | 27.5 dB, +1 % | 29.1 dB, +1 % | 28.1 dB, +1 % | 18.8 dB, +42 % | 39.8 dB, +15 % | 1.0 to 1.2 | 1.1 to 1.2 | 2 |
| `probes` | 28.7 dB, +1 % | 28.8 dB, +1 % | 29.3 dB, +1 % | 28.1 dB, +2 % | 31.6 dB, +1 % | 41.8 dB, +12 % | 1.2 to 1.5 | 1.3 to 1.7 | 2 |
| `screen` | 28.9 dB, +2 % | 28.8 dB, +2 % | 29.0 dB, +2 % | 28.4 dB, +3 % | 30.3 dB, +6 % | 39.5 dB, +16 % | 1.4 to 1.6 | 1.5 to 1.7 | 12 |
| `low` | 28.9 dB, +1 % | 28.9 dB, +1 % | 29.1 dB, +1 % | 28.1 dB, +2 % | 32.3 dB, +6 % | 42.0 dB, +11 % | 1.4 to 1.6 | 1.9 to 2.2 | 12 |
| `medium` | 30.6 dB, 0 % | 30.5 dB, 0 % | 30.1 dB, 0 % | 30.1 dB, +1 % | 34.2 dB, +4 % | 44.2 dB, +8 % | 1.4 to 1.7 | 2.9 to 3.2 | 12 |
| `high` | 31.6 dB, 0 % | 31.5 dB, 0 % | 31.3 dB, 0 % | 31.3 dB, +1 % | 35.6 dB, +3 % | 45.8 dB, +6 % | 2.9 to 3.3 | 9.8 to 12.4 | 42 |

`still`: nothing moves. `lamp`: a lamp moves. `box`: a crate moves. `walk`: the camera moves.
`dark`: the sun went out 30 frames ago, and a glowing strip lights the room. `cell`: see below.

`probes` look much better than `raster` for less than a millisecond. The dearer tiers mostly add
shadows and reflections: the numbers of `screen` are no better than those of `probes`, but the
mirror ball shows more of the room.

At 1920 × 1080 the whole frame of `still` takes this many milliseconds:

| | raster | baked | probes | screen | low | medium | high |
| --- | --- | --- | --- | --- | --- | --- | --- |
| hardware | 1.2 | 3.2 | 3.5 | 3.6 | 3.7 | 4.1 | 10.5 |
| shaders | 1.3 | 3.2 | 3.5 | 3.9 | 5.2 | 8.5 | 37.8 |

The processor tells the card each frame where everything is. That takes it 0.6 ms for 100 things, 0.8 ms
for 1,000 and 3 ms for 10,000 with hardware, and 0.06, 1.7 and 24 ms without.

A game does not know its rooms. Its probes are 1.5 m apart, 36 × 15 × 36 m around the camera, and
a quarter of them has its turn in each frame. They cost more and fit less well:

| | still | dark | cell | GPU ms, hardware | GPU ms, shaders | MB |
| --- | --- | --- | --- | --- | --- | --- |
| `raster` | 20.8 dB, 0 % | 18.8 dB, +38 % | 11.6 dB, +494 % | 0.6 | 0.4 to 0.7 | 0 |
| `corners` | 20.8 dB, 0 % | 19.0 dB, +36 % | 11.8 dB, +485 % | 0.6 to 0.9 | 0.6 to 0.9 | 0 |
| `probes` | 26.4 dB, +3 % | 27.9 dB, +6 % | 34.2 dB, +25 % | 1.6 to 2.0 | 1.7 to 2.2 | 52 |
| `screen` | 28.0 dB, +3 % | 28.1 dB, +10 % | 35.6 dB, +26 % | 1.8 to 2.3 | 1.9 to 2.0 | 61 |
| `low` | 28.7 dB, +2 % | 30.1 dB, +10 % | 35.2 dB, +23 % | 1.8 to 1.9 | 2.3 to 2.5 | 61 |
| `medium` | 30.5 dB, +1 % | 32.9 dB, +6 % | 37.6 dB, +20 % | 1.9 to 2.0 | 3.3 to 3.7 | 61 |
| `high` | 31.6 dB, 0 % | 35.2 dB, +4 % | 39.6 dB, +16 % | 3.4 to 3.7 | 10.1 to 12.8 | 91 |

The scene for the rays takes 48 MB here, and 14 MB at first in a game, which grows when its scene
does. With hardware the buffers are smaller (32 MB here), but the card has trees of its own, whose
size it does not tell.

## When the light changes

Frames after the sun went out. `raster` does not react at all: its bounced light is the sky.

| | 1 | 4 | 12 | 30 |
| --- | --- | --- | --- | --- |
| `raster` | 18.8 dB, +38 % | 18.8 dB, +38 % | 18.8 dB, +38 % | 18.8 dB, +38 % |
| `corners` | 19.0 dB, +36 % | 19.0 dB, +36 % | 19.0 dB, +36 % | 19.0 dB, +36 % |
| `baked` | 18.8 dB, +42 % | 18.8 dB, +42 % | 18.8 dB, +42 % | 18.8 dB, +42 % |
| `probes` | 19.1 dB, +40 % | 25.2 dB, +17 % | 30.3 dB, +6 % | 31.6 dB, +1 % |
| `screen` | 18.4 dB, +45 % | 22.4 dB, +29 % | 27.0 dB, +16 % | 30.3 dB, +6 % |
| `low` | 20.2 dB, +36 % | 24.2 dB, +23 % | 28.3 dB, +14 % | 32.3 dB, +6 % |
| `medium` | 22.6 dB, +28 % | 26.2 dB, +19 % | 30.2 dB, +11 % | 34.2 dB, +4 % |
| `high` | 23.3 dB, +26 % | 27.4 dB, +17 % | 31.4 dB, +10 % | 35.6 dB, +3 % |

Direct light and its shadows are never late. Bounced light is: half of the difference is gone after
4 to 8 frames, and most after 12 to 30 (0.2 to 0.5 s). With the probes of a game it takes about twice as long.
`baked` light stays as it was.

![The sun has gone out: raster, probes, medium and the reference](results/dark.png)

## Light that leaks

`cell` is a closed room with one weak lamp, behind a wall of 10 cm from the sunny one. `raster`
lights it with the sky, 6 times as bright as it should be. Probes a metre apart leak a little
(+12 %), those of a game twice as much (+25 %). The rays end in the probes and bring some of that
along: `high` is 6 % too bright. Without probes at their ends it was about 16 % too dark, as three bounces
are not enough in a closed room.

![A closed cell: raster, probes, medium and the reference](results/cell.png)

## What it runs on

Rays use the card's ray tracing hardware where they can, and are followed by ordinary shaders through a
tree of boxes everywhere else. So every card that draws 3D in Sprout can do it, and nobody has to
choose. The first line that this program prints says which it is.

Hardware is used on Direct3D 12 and Vulkan when the card has ray queries. On Direct3D 12 it also
needs Microsoft's shader compiler, `dxcompiler.dll`, which comes with the Windows SDK. Exported games do not
bring it along, so on a computer without it shaders follow the rays.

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
- Without hardware for rays, `high` is too slow for 60 frames a second at 1920 × 1080 on this card.
- Measured on Direct3D 12 with one card. On Vulkan `--check` passes on the same card, both ways.
  Metal, WebGPU and phones have not been measured.
