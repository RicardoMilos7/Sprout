# sprout_render_trace

Shadows, reflections and bounced light by following rays, for scenes that
`sprout_render3d` draws. It needs storage buffers and no ray tracing hardware.
[What each tier looks like and costs](../../games/trace-demo/README.md).

- `TraceScene`: meshes, pictures, paints, places and lights as rays see them. A mesh gets
  its tree once, on the processor; `place` builds the small tree over all places each frame.
  Everything has a limit (`TraceLimits`), and a scene that does not fit is an error.
- `LiveTracer`: a few rays for each pixel and frame, calmed over time and between
  neighbours. `TraceQuality.low()`, `medium()` and `high()` are the tiers.
- `PathTracer`: whole paths of light, more with each call. The reference for the rest.
- `cast_rays`: what single rays meet, for tests and tools.

## A frame

```carrot
renderer.set_traced_light(&device, true)?         // once; needs HDR and motion vectors
let mut scene = TraceScene.new(&device)?
let mut live = LiveTracer.new(&device, TraceQuality.medium())?

// each frame
scene.set_lights(&device, &rig)?
scene.place(&device, places)?
renderer.draw_surface(&device, &camera, &queue)?  // normals, roughness, depth, motion
live.run(&device, &renderer, &scene, &camera)?
let _ = renderer.draw(&device, &camera, &queue, clear)?
```

After an error, call `set_traced_light(&device, false)` and draw on: the renderer is back to
shadow maps and the light of the sky. Call `live.reset()` when the camera jumps.

Games made in Studio need none of this. They have a setting, and `sprout_player` does the
rest.

## How it works

`rays.wgsl` finds hits, and is the only shader that knows how. `live.wgsl` starts rays from
the surfaces that were drawn: one towards the sky and what is around, one along the
reflection, one towards the sun. `filter.wgsl` first adds up frames, following each surface
by its motion and each sharp reflection by where the reflected thing seems to be, then
smooths between neighbours on the same surface, less where many frames agree. At half the
size, each pixel takes the light of the traced neighbours that lie on its surface.

`path.wgsl` shares its sums with the fast tiers and leaves out their shortcuts. It is checked
against the light in a closed box, which is known. `brightest` bounds rare, very bright paths; without it
the reference has white dots, with it such light is a little too dark.
