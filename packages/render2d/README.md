# sprout_render2d

A renderer for top-left-origin game coordinates. Supply a native/window or offscreen `gpu.Texture`; the renderer does not own the window or pump input. The [executable pixel oracle](../../games/sprites-demo/src/main.ct) is a small working example. RGBA colors use straight `0xRRGGBBAA`.

## Start with a rectangle

```carrot
use gpu.{Device, GpuError, Texture}
use sprout_render2d.{Camera2d, SpriteBatch, SpriteRenderer}

fn draw_game(device: &mut Device, target: &Texture,
             sprites: &SpriteRenderer, batch: &mut SpriteBatch): Result<(), GpuError> {
    if let Option.Some(camera) = Camera2d.fit(320.0, 180.0, target.width(), target.height(), true) {
        batch.begin(camera)
        let _ = batch.rect(24.0, 18.0, 6.0, 42.0, 0x78ddbaff)
        sprites.draw(device, target, batch, 0x12202aff)?
    }
    Result.Ok(())
}
```

Create `SpriteRenderer.new(&device)` and `SpriteBatch.new(max_visible)` **once**. `begin` reuses capacity and applies the camera. `fit(..., true)` picks an integer scale if the target is big enough and centers the result; small displays downsample rather than cropping. `Camera2d.viewport` fits an independent subview, supports a world origin, and `to_world` rejects letterbox pixels. Rects and images report `Drawn`, `Culled`, `NotBegun`, or `Full` rather than silently growing the queue.

## Atlas images, tile maps and text

- `SpriteBatch.sprite(dst, AtlasRegion.pixels(...).unwrap(), tint)` submits one textured instance. Choose nearest filtering for pixel art (the default). `crop(x0,y0,x1,y1)` takes normalized edges **within the selected region**, not the entire texture. `draw_atlas` clears the target; `append_atlas` loads its existing pixels. Use one batch per adjacent atlas run to preserve painter order.
- `AtlasGrid.new(w,h,tile_w,tile_h,margin,spacing)` maps tile IDs to bounded regions. `TileLayer.set(col,row,Option.Some(id))` sets a cell; `None` clears it. `layer.draw(batch, grid, world_rect)` visits only the cells intersecting the camera. Its stats distinguish actual draws from full batches and invalid tile IDs.
- Prepare labels **before** drawing. Carrot’s official `fonts.Font` shapes text (including positioning and cluster order). Create one `GlyphAtlasBuilder` page, call `include(face_key, &font, &run)` for each already shaped run, then `finish(&device)`. A face key identifies the exact face, pixel size and raster options; do not reuse it with a different font. Whitespace keeps its shaped advance without generating a quad. Duplicate glyphs consume just one region. Color glyphs preserve their color, with tint opacity applied; grayscale glyphs take the tint color.
- Draw a label with `atlas.queue(batch, face_key, &run, baseline_x, baseline_y, rgba, clip)`. The baseline is **not the top-left**; to position from the top, add the run ascent. Optional clipping adjusts both destination and UV, so partially hidden glyphs do not stretch. Call `sprites.append_atlas(device, target, batch, atlas.texture())` to compose text over the game. A missing glyph, full sprite queue, or full atlas is observable; rebuild/grow a page at an asset boundary instead of hiding the condition. Shape and position multiple lines yourself using the official wrapping API. See [verified label, tiles and particles](../../games/sprites-demo/src/features.ct).

## Turned and scaled pixel art

`CrispSprites.new(&device, atlas, SpriteEdges.Analytic, most)` draws `CrispSprite`s at any
angle, size and position. No mode filters the finished picture, so pixel art stays sharp,
and on whole pixels at a whole-number scale every mode gives the same bytes.

| `SpriteEdges` | Choose it for |
| --- | --- |
| `Analytic` | nearly everything: outlines and texel borders are exact, texels keep one width at any scale. Not for tiles that touch at a fraction of a pixel: a faint seam shows |
| `Msaa` | large or touching shapes; the texels inside are not smoothed |
| `AlphaToCoverage` | many cut-out pictures without an order from back to front; half-transparent ones become coarse |
| `Off` | the look of a low-resolution screen |

`Msaa` and `AlphaToCoverage` need an RGBA8 target and take four times its memory.
[Pictures, distances from a reference and cost](../../games/aa-demo/README.md#pixel-art-in-2d).

## Static geometry, lights and particles

- `SolidLayer` is an alternative GPU path for many solid rectangles. `add` returns a typed slot key; `set_rect` and `set_color` dirty geometry and color independently. Unchanged frames upload no instances. Updates send **the dirty span** (not an allocation or individual GPU call per sprite). `reframe` reprojects from retained world positions after a camera/target change. `clear` invalidates old keys. Subject to GPU limits; regular textured sprites remain available separately.
- `Lighting2d.new(device, scene_texture, light_capacity, box_capacity)` creates a **different** output target. Accumulate finite point lights and axis-aligned hard shadow casters in pixels of the scene; `draw(device, ambient)` takes a scalar ambient factor from 0 to 1, and `output()` can feed the next graph pass. Small-scene algorithm: radial squared attenuation and ray/box intersections on the GPU. Static light lists are not uploaded per frame. Complexity scales with visible pixels × lights × candidate boxes; this is **not** the later clustered/mobile many-light scheduler. [Analytical light oracle](../../games/sprites-demo/src/light_oracle.ct).
- `ParticlePool.new(max)` owns a bounded CPU simulation; `emit`, `tick(dt, gravity_y)`, then `draw(batch)`. Supply a fixed timestep and generate randomness from game-owned seeds. Expired particles are removed without disturbing surviving painter order. This path is for solid 2D effects, not 3D volumetrics.
- Draw shared debug lines or bounds **after** world geometry using [sprout_render](../render/README.md). Keep straight colors as the API expects rather than premultiplying twice.

Use the [verified sprite benchmark](../../games/sprites-demo/README.md) to compare preparation, completion-fenced frame time, uploads and RSS. Software-adapter pixels are real; the 100k-at-60-FPS **physical hardware** gate remains open.

### Sparse retained edits

Each tint or position stream tracks at most eight disjoint dirty ranges in
fixed storage. Neighboring edits coalesce; overflow merges the closest two
ranges so submitted GPU writes remain bounded. Dense changes are still one
write and a static frame still sends nothing. `Upload.geometry_writes` and
`color_writes` report the actual queue writes alongside their byte counts.
Editing only slots 0 and 99,999 in a 100k scene now sends 8 tint bytes, not a
400,000-byte span (or 32 position bytes, not 1,600,000). This is an exact
payload reduction for that workload, not a claim about physical GPU FPS.
