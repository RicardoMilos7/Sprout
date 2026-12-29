# Performance

Every budget of [ENGINE.md §14](../ENGINE.md), measured on the [reference PC](reference-hardware.md) (Ryzen 7 5800X3D,
Radeon RX 7800 XT, Windows 11) on December 29, 2026, with release builds at commit `dba70c7`. A chat program and a
screen recorder were open. All budgets hold; the goal of one second for a script edit is not reached yet.

| Measure | Budget, ms | Median | p99 | p99.9 | Worst | Missed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Editor input until drawn, 10,000 objects | 16.0 | 3.36 | 9.40 | – | 10.1 | 0 of 400 |
| Script edit to running code (goal 1 s) | 3,000 | 1,670 | 2,201 | – | 2,201 | 0 of 16 |
| Texture and shader reload | 500 | 31.4 | 46.5 | – | 47.2 | 0 of 101 |
| ECS: move 100,000 entities | 2.00 | 0.42 | 0.70 | – | 0.72 | 0 of 201 |
| 2D: 100,000 sprites, 1080p | 16.7 | 3.46 | 4.46 | 5.03 | 5.12 | 0 of 1,200 |
| 3D: 10,000 meshes, all shadows drawn anew, 1080p | 16.7 | 1.23 | 2.01 | 6.93 | 7.03 | 0 of 1,200 |
| 3D: 1,000 moving lights, 8 with shadows, 10,000 boxes, 1080p | 16.7 | 6.59 | 12.0 | 12.7 | 12.7 | 0 of 1,200 |
| the same in the light quality | 16.7 | 5.75 | 8.22 | 10.8 | 11.0 | 0 of 1,200 |
| Physics: 5,000 active 2D bodies | 16.7 | 7.12 | 8.12 | – | 8.16 | 0 of 201 |
| Physics: 1,000 active 3D bodies | 16.7 | 1.60 | 1.91 | – | 2.00 | 0 of 600 |
| A small 3D game, simulation and picture, 1080p | 16.7 | 0.66 | 1.29 | 5.83 | 6.50 | 0 of 3,000 |

| Measure | Budget | Result |
| --- | ---: | ---: |
| Studio's workspace shown after a cold start | 2 s | 0.74–0.78 s |
| Studio at rest, of one processor core | 1% | 0.02% |
| Studio's memory with a small project | – | 214 MiB |
| Most memory of an exported game with an empty 2D scene | – | 204 MiB |
| Most memory of an exported game with an empty 3D scene | – | 211 MiB |

[Every sample](../benches/baselines/budgets-windows-reference.json). Drawn frames are timed until the graphics card has
finished them, off-screen. The 99.9th percentile is given from 1,000 samples on.

A steady frame of a game must request no heap memory. That is counted, not timed, in
[`benches/game_stage.py`](../benches/game_stage.py), for each push that touches the engine's core.

```sh
python benches/budgets.py --machine-id MY-PC --out before.json
python benches/budgets.py --machine-id MY-PC --out after.json --baseline before.json
```

It takes about three minutes after the builds. The second line fails if a median or a 99th percentile got more than 10%
slower. Only receipts of the same machine, system and settings are compared.

## What was slow

- **Moving 100,000 entities** missed its 2 ms at the 99th percentile (2.16 ms) when another program shared the processor
  core. The loop looked up the column again for each row. It now does so once for each table: 1.09 → 0.42 ms.
- **Every frame of a big scene** read each entity's authored id through two other lists. The ids now lie beside the rows,
  which saves about 1 ms with 100,000 entities.
- **The scene with 1,000 lights** sorted all boxes twice a frame. They are now grouped by counting: 9.3 → 6.6 ms.
- **A script edit** takes 1.7 s, nearly all of it in the compiler and linker.

## Next to Godot and Bevy

The same PC and hour, three rounds in which the engines took turns: Godot 4.8 (Forward+, Direct3D 12, Jolt for 3D
physics) and Bevy 0.20.1 (Rust release build, Vulkan, its default here).

| Scene | Engine | Median, ms | p99 | p99.9 | Worst | Over 16.7 ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 100,000 sprites, all changed in each frame | Sprout | 3.49 | 4.62 | 5.32 | 9.04 | 0 of 1,800 |
|  | Godot | 2.17 | 3.36 | 6.11 | 6.33 | 0 of 1,800 |
|  | Bevy | 88.42 | 106.39 | – | 109.28 | 360 of 360 |
| The same sprites, nothing changed | Bevy | 7.67 | 8.80 | 9.33 | 9.56 | 0 of 1,800 |
| 10,000 boxes, 1,000 moving lights, 8 with shadows | Sprout | 6.62 | 10.96 | 12.21 | 12.38 | 0 of 1,800 |
|  | Godot | 11.45 | 15.62 | 18.28 | 18.45 | 8 of 1,800 |
|  | Bevy | 4.63 | 5.59 | 6.40 | 6.55 | 0 of 1,800 |
| 1,000 awake 3D bodies, one step | Sprout | 1.62 | 1.94 | 2.04 | 2.06 | 0 of 1,800 |
|  | Godot | 1.16 | 1.53 | 3.89 | 4.04 | 0 of 1,800 |
| 5,000 awake 2D bodies, one step | Sprout | 7.09 | 7.70 | – | 7.83 | 0 of 603 |
|  | Godot | 22.09 | 37.28 | 41.64 | 41.87 | 1800 of 1,800 |
| Move 100,000 entities in one system | Sprout | 0.42 | 0.74 | – | 0.80 | 0 of 603 |
|  | Bevy | 0.12 | 0.24 | 0.39 | 0.44 | 0 of 1,800 |

[Every sample](../benches/baselines/engines-windows-reference.json). In short: Sprout is the fastest here in none of the
drawn scenes. Bevy draws the scene of lights in 70% of Sprout's time, and moves entities more than three times as fast.
Godot is faster with the sprites and with 3D physics. Sprout is ahead of Godot with lights and with 2D physics.

What to know before comparing:

- **Timing.** Sprout's time ends when the graphics card is done, and nothing overlaps. Godot and Bevy are timed from one
  frame's start to the next, while the processor may already prepare the following frame. This is to Sprout's disadvantage.
- **Sprites.** Sprout and Godot (`MultiMesh`) are handed one list of all sprites; Godot's was made beforehand, so that no
  script is timed. In Bevy each sprite is an entity, and changing all of them is its slow case. So its unchanged scene is
  shown too.
- **Lights.** All three draw the same boxes, lights and camera path with HDR, bloom, ambient occlusion and 2048² sun
  shadows. The effects themselves differ, as do lamp shadow sizes (Sprout and Bevy 512², Godot's own choice from its
  atlas) and sun shadow ranges (three; Godot has two or four, so four). Sprout also draws motion vectors.
- **Physics.** One step of the same pile. Sprout uses eight workers and also reads back all bodies and contacts; Godot's
  time includes the rest of an empty frame. Bevy has no physics of its own.
- **Entities.** One system on one thread, without drawing.

The scenes are in [`benches/engines`](../benches/engines), written from the numbers in Sprout's benchmarks; no code or
assets were copied. With Godot 4.8 and cargo installed:

```sh
python benches/compare_engines.py --machine-id MY-PC --out engines.json --pictures pictures
```

## Weak computers

| | Graphics card | Without one (`--software`) |
| --- | ---: | ---: |
| `room-demo`, 3D, 1600×900 window | 162 pictures a second | 10 |
| Platformer starter, 2D, 1600×900 window | 164 pictures a second | 10 |

With a graphics card the 165 Hz display sets the pace. Without one, Windows' software renderer draws on the processor. The
game keeps its speed, but 10 pictures a second are not smooth: such a computer can show a game, not play it well.
The light quality that such computers, phones and browsers get is in the first table, measured on the reference card. No
phone, integrated graphics or old card has been measured.

## Long runs

[A nightly job](../.github/workflows/game-soak.yml) swaps a game's code ten thousand times on Linux and macOS and fails if
memory grows. It also runs the engine's tests with the address and undefined-behavior sanitizers.
