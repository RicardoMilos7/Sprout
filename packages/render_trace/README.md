# sprout_render_trace

Shadows, reflections and bounced light, by following rays and from probes, for scenes that
`sprout_render3d` draws. It needs storage buffers. Ray tracing
hardware makes it faster, and it works without.
[What each tier looks like and costs](../../games/trace-demo/README.md).

- `TraceScene`: meshes, pictures, paints, places and lights as rays see them. A mesh gets
  its tree once, on the processor; `place` builds the small tree over all places each frame.
  Everything has a limit (`TraceLimits`), and a scene that does not fit is an error.
- `LiveTracer`: a few rays for each pixel and frame, calmed over time and between
  neighbours. `TraceQuality.low()`, `medium()` and `high()` are the tiers.
- `ProbeField`: a grid of probes that knows the light from every side. A few rays a frame keep
  it up to date; `bake`, `save` and `load` make it baked light.
- `GlobalLight`: the best tier of indirect light that works, from rays down to baked light.
- `PathTracer`: whole paths of light, more with each call. The reference for the rest.
- `cast_rays`: what single rays meet, for tests and tools.

## A frame

```carrot
renderer.set_traced_light(&device, true)?         // once; needs HDR and motion vectors
let mut scene = TraceScene.new(&device)?
let mut light = GlobalLight.new(&device, GlobalPlan {
    most: .RayTraced,
    rays: TraceQuality.medium().with_probes(),
    probes: FieldPlan.over(low, high, 1.0),       // or around_camera() for any world
    baked: Option.None,
})?

// each frame
scene.set_lights(&device, &rig)?
scene.place(&device, places)?
renderer.draw_surface(&device, &camera, &queue)?  // normals, roughness, depth, motion
light.run(&device, &renderer, &scene, &camera)?
let _ = renderer.draw(&device, &camera, &queue, clear)?
```

After an error, call `set_traced_light(&device, false)` and draw on: the renderer is back to
shadow maps and the light of the sky. Call `light.cut()` when the camera jumps.

Games made in Studio need none of this. They have a setting, and `sprout_player` does the
rest.

## Design note: indirect light in tiers

Light that bounced has to reach every game, so it comes in four tiers. All write the same two
pictures, light from around and light from ahead (reflections), and the renderer reads those
instead of the light of the sky.

| Tier | Where light comes from | Follows moving lamps and things | Work for a frame |
| --- | --- | --- | --- |
| `Baked` | probes, filled once or loaded | no, except the direct light and its shadows | 8 probes for each pixel, twice |
| `IrradianceProbes` | the same probes, kept up to date | yes, over some frames | and a fixed number of rays: probes × rays ÷ turns |
| `ScreenSpace` | the last picture where it shows what a ray meets, or else the probes | yes, what is in the picture at once | and 12 and 40 steps over the depth for each fourth pixel |
| `RayTraced` | rays from the pixels; their paths end in the probes | yes | and 1 to 6 rays a path, for each fourth or each pixel |

- **Limits.** No tier's work depends on how much moves or changes. It is set by the size of the
  picture, `FieldPlan` (at most 16,384 probes with 256 rays each) and `TraceQuality`. Only a
  single ray costs more in a larger scene. `select_gi_tier` picks a tier for a budget.
- **Fallback.** `GlobalLight` tries the tier it was asked for. If its shaders, pictures or a
  frame fail, it goes on with the next lower one in the same frame; `tier()` says which one is
  in use and `refused()` why the others are not. Below `Baked` there is an error, and the
  caller turns traced light off: shadow maps and the light of the sky are left. Probes that
  follow the camera cannot be baked, so there the ladder ends at `IrradianceProbes`.
- **Leaks.** Each probe also keeps how far it sees in each direction. A surface takes little from
  a probe that something hides, and nothing from one inside a wall. What is left depends on the
  distance between probes: a wall needs a probe on its own side nearby.
- **Change.** A probe keeps 95 % of its light each frame, and as little as 10 % while the mean of
  all its rays says that the light has changed. Single directions do not count, as they change by
  chance.
- **One probe grid for all.** Rays that end in the probes get the light of all bounces for the
  price of one. `low` is 1 % too bright with them and was about 10 % too dark, and 4 dB further from the
  reference.

Not chosen: lightmaps (they need a second set of texture coordinates in every mesh, and give no
reflections) and spherical harmonics for the probes (the mean light of a room has too sharp edges
for nine numbers, and they hold no distances against leaks).

[What each looks like, costs and gets wrong](../../games/trace-demo/README.md).

## How it works

`rays.wgsl` finds hits by walking through a tree of boxes. On a device with `ray_query`,
`rays_card.wgsl` asks the card's hardware instead: `TraceScene` then has the card build one tree for
each shape and one over all places, which `place` rebuilds each frame. `way.ct` picks one of the
two, and nothing else knows how a hit is found. `TraceScene.on_hardware()` says which it is. Ask
for `Features.ray_query` when opening a device; `sprout_window.usual_device()` does. `live.wgsl` starts rays from
the surfaces that were drawn: one towards the sky and what is around, one along the
reflection, one towards the sun. `filter.wgsl` first adds up frames, following each surface
by its motion and each sharp reflection by where the reflected thing seems to be, then
smooths between neighbours on the same surface, less where many frames agree. At half the
size, each pixel takes the light of the traced neighbours that lie on its surface.

`field.wgsl` keeps the probes up to date and `probes.wgsl` asks them. Each has three small square
pictures of all directions: light for matt surfaces, light for reflections, and distances.
`glimpse.wgsl` holds the two tiers without rays.

`path.wgsl` shares its sums with the fast tiers and leaves out their shortcuts. It is checked
against the light in a closed box, which is known. `brightest` bounds rare, very bright paths; without it
the reference has white dots, with it such light is a little too dark.
