# Smooth edges, compared

Draws one yard with fences, wires thinner than a pixel, tiles and polished metal in
every way that Sprout can smooth edges, and measures how far each is from a reference:
the same frame drawn 64 times, shifted by eighths of a pixel, and averaged as light.

![The camera turns by eight pixels a frame](results/turn.png)

```sh
carrot run games/aa-demo --release --locked                       # all cases and ways
carrot run games/aa-demo --release --locked -- --case turn --mode taa,tsr50 --images out
carrot run games/aa-demo --release --locked -- --cost --size 1920x1080
carrot run games/aa-demo --release --locked -- --flat             # pixel art in 2D
carrot run games/aa-demo --release --locked -- --dynamic          # hold a frame time
carrot run games/aa-demo --release --locked -- --check --size 320x180
```

`--check` needs no particular computer: it fails when a way gets worse than its bound,
and runs on software Vulkan for every change of the engine.

## The ways

| Name | What it does | In a game's settings |
| --- | --- | --- |
| `off` | nothing | `off` |
| `fxaa` | one pass over the finished picture | `fxaa` |
| `smaa` | three passes that follow outlines, upright and level ones only | `smaa` |
| `msaa4` | four samples a pixel along the edges of triangles | |
| `msaa4_cut` | the same, and in the holes of cutout materials | `msaa` |
| `ssaa4` | four times the pixels | `supersampled` |
| `smaa_t2` | `smaa` and the last frame, shifted by half a pixel | |
| `taa` | frames shifted by parts of a pixel add up | `temporal`, the usual one in 3D |
| `taa_spec` | `taa`, and highlights smaller than a pixel become softer | |
| `tsr77`, `tsr67`, `tsr50` | `taa`, drawn at 77, 67 or 50 % of the width and height | drawn size |

## How close

960 × 540 on a Radeon RX 7800 XT, eight frames each, as PSNR in dB: more is closer.
All numbers are in [results/rx7800xt.json](results/rx7800xt.json).

| | still | glide | turn | pass | cut | shine | hammered | leaves |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `off` | 31.2 | 31.2 | 31.3 | 31.2 | 33.1 | 35.0 | 37.3 | 30.2 |
| `fxaa` | 35.5 | 35.5 | 35.5 | 35.5 | 36.0 | 38.0 | 38.7 | 34.2 |
| `smaa` | 34.8 | 34.8 | 35.1 | 34.8 | 36.5 | 37.5 | 37.9 | 33.9 |
| `msaa4` | 38.3 | 38.2 | 38.5 | 38.3 | 40.5 | 40.5 | 40.9 | 33.8 |
| `msaa4_cut` | 38.3 | 38.2 | 38.5 | 38.3 | 40.5 | 40.5 | 40.9 | 37.1 |
| `ssaa4` | 36.4 | 36.4 | 36.5 | 36.4 | 38.1 | 38.1 | 39.5 | 35.4 |
| `smaa_t2` | 36.2 | 36.1 | 35.4 | 36.1 | 37.2 | 37.3 | 38.6 | 35.1 |
| `taa` | 42.1 | 39.9 | 37.2 | 41.2 | 39.5 | 38.5 | 42.1 | 38.0 |
| `taa_spec` | 31.2 | 31.0 | 30.6 | 31.2 | 39.5 | 28.8 | 42.1 | 30.7 |
| `tsr77` | 40.4 | 38.2 | 35.2 | 39.4 | 36.6 | 35.3 | 40.4 | 36.5 |
| `tsr67` | 39.2 | 37.0 | 34.4 | 38.1 | 36.1 | 33.6 | 39.3 | 35.4 |
| `tsr50` | 36.1 | 34.6 | 32.5 | 35.0 | 33.1 | 30.5 | 37.3 | 33.2 |

`still`: nothing moves. `glide`: a third of a pixel a frame. `turn`: about eight pixels a
frame. `pass`: a crate passes a fence, which is hidden and seen again. `cut`: the frames
right after the camera jumped. `shine`: polished balls turn. `hammered`: dented plates turn.
`leaves`: slabs with leaves cut out of their picture, a third of a pixel a frame.

How much more or less the picture changes from frame to frame than the reference does,
in display codes (0 to 255): less is steadier.

| | still | glide | turn | pass | cut | shine | hammered | leaves |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `off` | 0.00 | 0.70 | 2.60 | 0.08 | 0.00 | 0.43 | 1.26 | 1.16 |
| `fxaa` | 0.00 | 0.69 | 2.02 | 0.06 | 0.00 | 0.28 | 1.16 | 1.01 |
| `smaa` | 0.00 | 0.71 | 2.00 | 0.06 | 0.00 | 0.25 | 1.17 | 0.98 |
| `msaa4` | 0.00 | 0.42 | 1.29 | 0.02 | 0.00 | 0.19 | 1.10 | 0.91 |
| `msaa4_cut` | 0.00 | 0.42 | 1.29 | 0.02 | 0.00 | 0.19 | 1.10 | 0.64 |
| `ssaa4` | 0.00 | 0.48 | 1.31 | 0.05 | 0.00 | 0.23 | 0.33 | 0.68 |
| `smaa_t2` | 0.80 | 0.93 | 2.18 | 0.86 | 0.61 | 0.73 | 1.04 | 1.13 |
| `taa` | 0.09 | 0.62 | 1.85 | 0.16 | 0.33 | 0.32 | 0.72 | 0.82 |
| `taa_spec` | 0.09 | 0.67 | 2.47 | 0.16 | 0.33 | 0.45 | 0.72 | 0.86 |
| `tsr77` | 0.11 | 0.71 | 2.42 | 0.21 | 0.42 | 0.42 | 0.81 | 0.93 |
| `tsr67` | 0.15 | 0.73 | 2.71 | 0.27 | 0.47 | 0.47 | 0.85 | 0.96 |
| `tsr50` | 0.31 | 0.84 | 3.40 | 0.45 | 0.56 | 0.61 | 0.94 | 1.08 |

Error where the picture has just changed, which is where ghosts would be:

| | still | glide | turn | pass | cut | shine | hammered | leaves |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `off` | 0.0 | 8.8 | 5.0 | 4.5 | 0.0 | 12.7 | 7.3 | 11.5 |
| `fxaa` | 0.0 | 7.5 | 3.4 | 3.4 | 0.0 | 7.3 | 5.4 | 8.5 |
| `smaa` | 0.0 | 7.3 | 3.5 | 3.1 | 0.0 | 6.5 | 6.1 | 7.6 |
| `msaa4` | 0.0 | 3.9 | 2.4 | 1.3 | 0.0 | 4.3 | 2.9 | 8.3 |
| `msaa4_cut` | 0.0 | 3.9 | 2.4 | 1.3 | 0.0 | 4.3 | 2.9 | 4.8 |
| `ssaa4` | 0.0 | 4.3 | 2.5 | 2.2 | 0.0 | 6.2 | 3.5 | 5.9 |
| `smaa_t2` | 0.0 | 7.6 | 4.0 | 3.7 | 0.0 | 10.0 | 7.7 | 8.1 |
| `taa` | 0.0 | 6.0 | 3.3 | 3.4 | 0.0 | 11.4 | 6.6 | 6.8 |
| `taa_spec` | 0.0 | 7.7 | 4.2 | 3.4 | 0.0 | 20.8 | 6.6 | 7.9 |
| `tsr77` | 0.0 | 7.4 | 4.2 | 4.5 | 0.0 | 16.5 | 7.5 | 8.2 |
| `tsr67` | 0.0 | 8.5 | 4.8 | 4.9 | 0.0 | 19.9 | 8.8 | 9.4 |
| `tsr50` | 0.0 | 10.5 | 5.9 | 7.1 | 0.0 | 27.3 | 10.9 | 11.9 |

`msaa4` is closer than four times the pixels in every case without cutouts, for a tenth to a
quarter of a millisecond, and nothing in it depends on earlier frames. Its samples lie where a nearly
level or upright edge shows four steps instead of two. Leaves need `msaa4_cut` (37.1 against 33.8 dB).
Where the camera turns fast and on turning balls it is the closest of all; `taa` is closer
where things move slowly or not at all. `taa` stays the usual way because it also smooths what is inside surfaces, can draw
smaller, and carries the light by rays.

`taa` is closer than four times the pixels in every case, though four times the pixels is
steadier, and leaves about as little behind as `fxaa` where the camera turns. It is worse than `ssaa4` where highlights glide over
polished balls: what a highlight leaves is not known to move with it. At half the size a
turning picture is barely closer than an unsmoothed one of full size (32.5 against 31.3 dB), with a
few broken spots in wires: use 67 % or more when it is fast enough.

`taa_spec` is further from the reference in every case with polished balls, because a small
highlight becomes a wide one, and it is no steadier. It is offered
(`ForwardRenderer.set_specular_filter`) and off.

## A character that bends

`walker` is a robot of six skinned parts that walks across the yard while its arms, legs
and body move, so each of its corners has a motion of its own. On the same card, with
Direct3D 12 (Vulkan gives the same, within 0.01 dB):

| | `off` | `fxaa` | `smaa` | `msaa4` | `taa` | `tsr67` |
| --- | --- | --- | --- | --- | --- | --- |
| PSNR | 31.2 | 34.6 | 34.4 | 37.3 | 40.2 | 38.0 |
| flicker | 0.09 | 0.07 | 0.06 | 0.03 | 0.18 | 0.25 |
| trail | 2.7 | 2.1 | 1.8 | 1.0 | 2.8 | 4.4 |

`taa` is closest, but changes more from frame to frame than no smoothing does.

`--crowd` times many characters that each hold a pose of their own, six parts of 576
corners each. It prints the motion pass alone, all passes, and the time from the first
new pose to the finished picture:

```sh
carrot run games/aa-demo --release --locked -- --crowd 1,100,500 --size 1920x1080
```

At 1920x1080 with Direct3D 12 on the same card, two runs, on a PC with OBS open:

| characters | motion pass | all passes | new pose to finished picture |
| --- | --- | --- | --- |
| 1 | 0.05 to 0.08 ms | 0.19 to 0.26 ms | 0.6 to 0.8 ms |
| 100 | 0.12 to 0.16 ms | 0.40 to 0.43 ms | 7 to 10 ms |
| 500 | 0.76 to 0.92 ms | 1.5 to 1.7 ms | 36 to 50 ms |

The motion pass stays under 1 ms. The last column is mostly the work of posing: every
character with its own pose is posed and sent to the card by itself, so 500 of them do
not fit in a frame of 60 FPS. Characters that share a pose are posed once.

## What it costs

Milliseconds on the RX 7800 XT for the whole yard, and until the picture is finished,
measured from the first command. Medians of 60 frames.

| | 1080p GPU | 1080p finished | 1440p GPU | 1440p finished | 1080p GPU, Vulkan |
| --- | --- | --- | --- | --- | --- |
| `off` | 1.01 | 1.18 | 1.46 | 1.61 | 1.04 |
| `fxaa` | 1.12 | 1.25 | 1.74 | 1.92 | 1.31 |
| `smaa` | 1.26 | 1.41 | 1.92 | 2.07 | 1.42 |
| `msaa4` | 1.09 | 1.23 | 1.66 | 1.81 | 1.19 |
| `msaa4_cut` | 1.10 | 1.24 | 1.72 | 1.89 | 1.17 |
| `ssaa4` | 3.10 | 3.27 | 5.26 | 5.43 | 2.35 |
| `smaa_t2` | 2.33 | 2.49 | 3.67 | 3.83 | 1.89 |
| `taa` | 2.01 | 2.16 | 3.19 | 3.40 | 1.57 |
| `taa_spec` | 2.03 | 2.19 | 3.19 | 3.38 | 1.60 |
| `tsr77` | 1.48 | 1.61 | 2.36 | 2.54 | 1.33 |
| `tsr67` | 1.32 | 1.47 | 2.08 | 2.26 | 1.47 |
| `tsr50` | 1.04 | 1.19 | 1.60 | 1.79 | 1.41 |

No way holds a frame back. `--dynamic` changes the drawn size to hold a time: with a target
between the times of 100 % and 50 %, three runs had a median 7 to 16 % under it, with 5 to 16
changes of size in 360 frames.

## Without a history

`--check` also breaks things on purpose. With its history thrown away before each frame,
`taa` stays closer than no smoothing. When nobody says that the camera jumped, the old
place is gone after six frames, within 5 dB. A wrong previous camera is forgotten after six
frames. A size that changes every third frame does no harm.

## Pixel art in 2D

![Turned and drifting pixel art](results/pixel-art.png)

`CrispSprites` of `sprout_render2d` smooths outlines without a filter over the picture.
PSNR in dB at 480 × 270, and GPU milliseconds for four layers of turned sprites at 1080p:

| | whole pixels | drift | turn | shrink | thin bars | ms |
| --- | --- | --- | --- | --- | --- | --- |
| `off` | same | 25.04 | 26.58 | 18.21 | 28.81 | 0.251 |
| `msaa4` | same | 25.17 | 26.70 | 18.37 | 37.88 | 0.339 |
| `coverage` | same | 25.17 | 26.70 | 18.37 | 37.88 | 0.318 |
| `analytic` | same | 43.63 | 37.52 | 38.72 | 38.98 | 0.406 |
| `doubled` | same | 30.99 | 35.67 | 25.76 | 38.07 | 0.649 |

On whole pixels at a whole-number scale, all of them give the same bytes as no smoothing.
`analytic` takes the exact mean of the texels under each pixel, so texels keep one width at
any scale. `msaa4` and `coverage` smooth the outline of the quad, not the texels in it.
Games made in Studio draw 2D as `doubled`, unless their edges are `off`.

## Limits

- `msaa4` and `msaa4_cut` do nothing inside a surface: textures, bumps and small highlights
  shimmer as without smoothing. Light is averaged before it is fitted to the display, so the
  edge of something far brighter than the display still has steps. Light by rays needs `temporal`.
- On Vulkan, `msaa4_cut` is `msaa4`: the shader compiler writes the sample mask in a form that
  Vulkan forbids, and AMD's driver crashes on it
  ([carrot#2264](https://github.com/RicardoMilos7/carrot/issues/2264)).
- `msaa4_cut` finds the holes in the shader. The alpha-to-coverage of the graphics card would
  also store the lower opacity, so that what is behind the whole picture shines through.
- Blended particles and sprites have no motion on purpose: no point of them is one surface
  from frame to frame. Where they cover a pixel, its history is marked as unknown.
- Without a graphics card, games draw without smoothing: there is no time for more passes.
- SMAA has no diagonal patterns, and is Sprout's own version without the published tables.
- Nothing here makes up frames, and nothing comes from a maker of graphics cards.
- Measured on Direct3D 12 and Vulkan (`--backend vulkan`), on one card. `--check` also runs on a
  software Vulkan driver, where alpha to coverage may choose other samples. Metal and WebGPU
  have not been measured.
