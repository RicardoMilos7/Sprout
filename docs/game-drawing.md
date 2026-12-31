# Draw with your own meshes, textures and shaders

Shapes, sprites and models cover what a scene shows. For what only the game can know, such as
a map coloured by its owners, a graph, fog or terrain, systems make **textures**, **buffers**
and **meshes**, and a **shader** of the project says how they look. The same works in 2D and 3D.

Open `games/atlas-demo` in Studio and press **Play**: a texture holds the number of a land at
each place, a buffer the colours by those numbers, and a mesh lifts the land out of the sea.

![The map in 3D](images/atlas-relief.png)

## Make and change them

```carrot
priv use sprout_game.{Graphics, Look, Phase, Query, Res, ResMut, ShaderMaterial, Texture, TextureKind, Time, resource, system}

#[resource]
struct Map {
    owners: Texture,
}
Map : Default {
    fn default(): Map {
        Map { owners: Texture.default() }
    }
}

#[system(Phase.Startup)]
fn draw_up(graphics: Graphics, map: ResMut<Map>, maps: Query<(&Look, &mut ShaderMaterial)>) {
    let mut map = map
    let owners = graphics.texture(256, 128, TextureKind.Whole)
    let colors = graphics.buffer(16 * 4)
    let _ = graphics.write(colors, 4, [0.8 as f32, 0.2, 0.2, 1.0].to_list().as_slice())
    for (_, shading) in maps.iter() {
        shading.set_texture("owners", owners)
        shading.set_buffer("land_colors", colors)
    }
    map.write().owners = owners
}

#[system]
fn grow(graphics: Graphics, map: Res<Map>, time: Res<Time>) {
    let _ = graphics.set(map.value.owners, time.value.frame as u32 % 256, 20, 1)
}
```

| Made with | Holds | Changed with |
| --- | --- | --- |
| `graphics.texture(w, h)` | Colours, `0xrrggbbaa` | `set`, `paint` (an area), `fill` |
| `graphics.texture(w, h, TextureKind.Whole)` | Whole numbers, for a shader | the same |
| `graphics.texture(w, h, TextureKind.Number)` | Numbers with a fraction, for a shader | `set_number`, `paint`, `fill` |
| `graphics.buffer(count)` | A row of numbers, for a shader | `write`, `write_whole` |
| `graphics.mesh(corners, triangles)` | `Corner`s: place, normal, `u` and `v`, colour | `set_corners` |

- **Use a texture** in `Sprite2D.texture`, `Material.color_map` and other picture fields:
  `sprite.texture = texture.name()`. **Use a mesh** with `look.mesh = mesh.name()`.
- **They are freed with their last user.** What nothing has used yet stays. A handle in a
  resource does not keep it; `graphics.keep(texture)` does.
- **Only changes travel.** 10,000 changed values cost 0.1 to 0.8 ms on the reference PC, all
  in all, and no object, material or pipeline is made again.
- They stay through a live reload with everything in them.

## Write a shader

A shader is a WGSL file anywhere in the project, with a function `paint`. It gets what the
surface is at one pixel and returns how it looks. Values, textures and buffers are declared by
name, without groups or bindings:

```wgsl
struct Values {
    sea: vec4f, // = #1c4a63ff
    wave_speed: f32, // = 0.6
}
var<uniform> values: Values;
var owners: texture_2d<u32>;
var<storage> land_colors: array<vec4f>;

fn paint(at: Surface) -> Paint {
    var out = painted(at);
    let place = vec2i(at.uv * vec2f(textureDimensions(owners)));
    let land = textureLoad(owners, place, 0).r;
    if land == 0u {
        out.color = values.sea * (1.0 + 0.1 * sin(at.uv.x * 60.0 + at.time * values.wave_speed));
        out.roughness = 0.25;
    } else {
        out.color = land_colors[land];
    }
    out.color.a = 1.0;
    return out;
}
```

- `Surface` has `place` (in the world), `normal`, `uv`, `color` (of the object), `pixel` and
  `time` in seconds. `Paint` has `color`, `glow` (light of its own, in linear numbers),
  `metallic`, `roughness` and `normal`. `painted(at)` is the plain surface to start from.
- `// = 0.6` after a value is what it starts as. Colours can be written as `#rrggbbaa`.
- `texture_2d<f32>` is a picture of the project, a colour texture or a `Number` texture, which
  has to be read with `textureLoad` too, directly and not in a function that gets the texture;
  `texture_2d<u32>` is a `Whole` texture, read with `textureLoad`, so nothing is mixed between
  two numbers. The samplers `linear`, `nearest` and `repeating` are there.
- In 3D the engine adds light, shadow and reflections to what `paint` returns. In 2D the
  colour is shown as it is.

Give an object the component **ShaderMaterial** and choose the file. The Inspector then has a
field for each value the file declares, with a colour picker for colours and a list for
pictures. Systems set them with `set_number`, `set_vector`, `set_color`, `set_texture` and
`set_buffer`. While the game plays, the **World** panel lists what systems made.

**Mistakes:** save the file and the picture changes. A mistake is told with its file and line,
such as `shaders/map.wgsl:12: no definition in scope for identifier: \`land\``, and the last
version without one stays. All shaders of a project are compiled before the first picture, so
nothing stutters when one is first used.

### Cutout surfaces

Put `// sprout: cutout` at the first nonblank line of your WGSL file if the
shader describes an opaque surface with holes (leaves, fences or map borders).
Return alpha below 0.5 from `paint` in the holes and otherwise at least 0.5.
For example:

```wgsl
// sprout: cutout
fn paint(at: Surface) -> Paint {
    var p = painted(at);
    p.color.a = select(0.0, 1.0, fract(at.uv.x * 6.0) < 0.45);
    return p;
}
```

The same cutoff, including a WGSL `discard`, applies to the picture, sun and
local-light shadows, and contact-depth image. The normal/depth and motion
inputs to the screen-space tracer also honor it; this does not put a made mesh
into the ray-tracing acceleration structure. Without the directive, the shader
keeps its existing solid or blended behavior. Use world position, UV and
material values to define holes; `Surface.pixel` is relative to each view and
may differ between the camera and a light's shadow atlas. Animated cutouts
refresh only local lights that can reach them.

Run this with a native GPU provider to compare the shader's coverage to a
genuinely cut mesh in sun light, a spot light and contact shading:

```sh
SPROUT_SHADER_CUTOUT_ONLY=1 carrot run games/mesh-demo --locked --release
SPROUT_SHADER_CUTOUT_ONLY=1 SPROUT_TEST_GL=1 carrot run games/mesh-demo --locked -O0
SPROUT_SHADER_CUTOUT_ONLY=1 SPROUT_TEST_PACKED_DEPTH=1 carrot run games/mesh-demo --locked -O0
```

## Limits

- A texture has up to 8192 values a side, a texture or buffer up to 16 million values, all of
  them together 32 million, and a mesh up to 200,000 triangles. A game can have 4096 of them.
- A shader has up to 8 textures and 4 buffers, a file up to 256 KB, a project 256 shaders.
- Ordinary blended project shaders do not cast cutout shadows. Opt into the binary coverage
  above for a shadow- and depth-writing surface with holes.
- Made meshes are not in ray traced light, and are picked by the box around them.
- Once a mesh is resident, `set_corners` sends only the affected triangles to its existing 2D
  or 3D vertex buffer. Every triangle sharing an edited corner is refreshed, including its
  derived flat normal. A new mesh, expired change history or changed index array needs a full
  upload; changing a corner that no triangle uses needs none.
- Pictures of a [screen](game-screens.md) are files of the project.
- `arrayLength` of a very small buffer can be larger than what was made; the rest is 0.
- **Compile time:** a shader costs about 1 s for 3D and 0.05 s for 2D on DirectX 12, once
  at the start.
- **Web:** a game with a scene cannot be exported to the web yet. Shaders use nothing that
  WebGPU does not have: at most 8 textures and 4 buffers.
- A `Whole` or `Number` texture initially owns only its sampled R32 image. Complete
  replacements, including a refresh after missed change history, write tight texels directly
  until the first sparse update or explicit binding of its backing as storage. Then the
  existing image seeds a row-padded storage buffer on the GPU; subsequent scattered changes
  use the old sparse upload and full-mip copy path, retaining both image and buffer identity.
  The pinned GPU API only supports sample-and-copy formats here; there is no public rectangular
  numeric texture write or storage-texture binding yet. Budget `4 * width * height` bytes
  for the image, and **only after backing is needed** add `4 * ceil(width/64) * 64 * height`
  bytes (at least 1024 bytes) for storage, before backend alignment. For a 65×3 texture,
  these are 780 and 1536 bytes respectively; a 2048×2048 texture avoids a persistent
  16 MiB buffer when only updated in full. These sizes count requested residency, not
  actual driver RSS or transfer time. Numeric textures cannot be shown as pictures:
  they produce a checkerboard.
- A texture of another kind than the shader declares is not read, and the reason is told.

Check it on this machine, with pixels compared and times measured:

```sh
carrot run packages/player --example own_drawing --release
carrot test packages/player --lib "numeric image plan preserves exact words" -j1
carrot test packages/player --lib "numeric textures are single-resident" --include-ignored -j1
carrot test packages/player --lib "200000 triangle mesh 1 percent edit before and after" --release --include-ignored -j1
```

The numeric GPU check and the 200k-triangle benchmark need a native GPU
adapter. The benchmark prints one line per sample plus medians for the old
whole-surface/full-buffer path and the 1% patch path, and checks both GPU
streams byte for byte.

## Pick an object from the game's picture

Add the built-in **Selectable** component to an object, or put
`Selectable { layers: 4 }` on it in a system. The mask is independent of
physics and draw order. Only visible geometry whose mask shares one or more
bits with the request is a candidate. The default component mask is 1; zero
opts an object out. A result names the live Sprout object, not a graphics API
instance index. Shared meshes and sprites still return individual object IDs.

```carrot
priv use sprout_game.{Commands, Input, Log, Res, ScreenRequest}

fn choose(input: Res<Input>, cmd: Commands, log: Log) {
    if let Option.Some(answer) = input.value.selection(1) {
        if let Option.Some(hit) = answer.hits.first() {
            log.info(format("Selected object {}", hit.object).as_str())
        }
    }
    if input.value.player_pressed(0, "primary") {
        if let Option.Some(player) = input.value.player(0) {
            if let Option.Some(at) = player.pointer {
                let _ = cmd.select_picture(ScreenRequest.point(1, at.x, at.y, layers: 4))
            }
        }
    }
}
```

Supply your game's bound action instead of `primary` if it uses another name.
Studio's **Play** window and an exported desktop game both answer requests
from the following picture. A request returns through the next sampled
`Input`; it is not a synchronous graphics call. `ScreenReply.picture`
identifies the observed frame, and `truncated` tells you if the cap hid more
matches. Read `why` for an unavailable camera, a point outside the picture,
or a point captured by a control. An ordinary miss has no hits and no error.

- A point defaults to the topmost matching object. Set `cap` to collect more
  in nearest-first order. In 2D the layer and drawn order determine the front;
  in 3D smaller projected camera depth is nearer.
- Set `region` on a request to `ScreenRegion.Rectangle(a, b)` or
  `ScreenRegion.Outline(points)`. A lasso uses the even–odd interior, so it
  can have a notch. At most 128 points and 128 object results are allowed.
  Area hits require an uncovered intersection with projected geometry.
- Coordinates are logical **window** pixels, including the toolbar and the
  letterbox offset. `ToWorld(point)` returns a ray, not an invented depth
  in 3D; `ToScreen(world)` returns both window and picture-local pixels.
  Set `camera = Option.Some(object_id)` to use a named 2D or 3D scene camera.
- Set `alpha = true` for a point pick that ignores fully transparent pixels
  of a CPU-readable sprite, including flipped and animated sheet frames.
  Made GPU-only textures, imported material maps, and custom shaders are
  geometric picks; the host does not stall to read masks back from the GPU.
- A presented pick is external input, not deterministic simulation state.
  Save/network the object decision or independently checked game command,
  not a renderer-specific screen query.

Imported animated models are picked at their current skinned and morphed pose.
The host shares model streams between instances and samples candidate corners
against the same palette as the graphics card; it does not read GPU buffers
while answering a game system. Check the deformation against mapped GPU
vertices and rendered silhouettes with
`carrot run games/skin-demo --locked --release -j1`. On Linux x86-64 Vulkan
(llvmpipe), the actual GPU positions matched CPU picking within 0.00002 across
10 valid poses and a rejected input frame; the before/after raster coverage was
267 and 374 pixels with zero overlap. The point, polygon, camera
and Stage handoff regressions are in
`carrot test packages/player --locked --lib 'screen query'`. Reference-PC
point and box timing is separate; use the ignored 10,000-object host benchmark
with `carrot test packages/player --locked --release --lib 'screen query 10000' --include-ignored`
and report the prepared query time and point/box medians and p99s. No reference-PC
timing receipt is recorded on this branch.

## Textures in game screens

For a color texture made by `Graphics.texture`, pass `texture.name().as_str()` to
`Ui.picture` or to `DrawMark.Image` in a drawing. The open screen keeps the texture alive,
just as a sprite or material does. A changed texture appears in the next game picture
without re-opening the view; an unchanged texture does not rebuild the UI image. Screen
previews use a bounded 512-pixel maximum edge from the original RGBA data, with no GPU
readback.

## Draw a screen element

```carrot,ignore
use sprout_game.{DrawMark, ScreenDrawing, Ui}

let marks = ScreenDrawing.new(240.0, 120.0)
    .with(DrawMark.Box { x: 0.0, y: 0.0, width: 240.0, height: 120.0, radius: 5.0, color: 0x12161cff })
    .with(DrawMark.Line { x1: 10.0, y1: 20.0, x2: 200.0, y2: 80.0, width: 2.0, color: 0x55cc88ff })
Ui.drawing("Survey map", marks).key("survey")
```

Marks are lines, rectangles, ovals, images or text, painted in list order. Give every
drawing a name that means something without its pixels. To make it interactive,
attach `.sends(&Survey { point: ScreenPoint.default() }, into: "point")`; a press
reports a `ScreenPoint` in the drawing's original units after any layout resize.
Keyboard or assistive activation chooses the center. Accessible tools see a named
Canvas with an activate action. Unchanged views keep their retained picture and the
game sends no new marks.

## A scene camera in an element

`Ui.camera("Scouting camera", ScreenCamera.new(entity_id, 320, 180))` displays the 2D
or 3D camera on that entity without making it the main game camera. Width and height
are the render resolution, each at most 512 pixels; ordinary UI sizing still controls
the placement. Up to two camera previews are rendered per game window. Preview
captures are reused until the scene, made graphics or animation changes. A changed
preview is captured and copied once; remove it from the view when it is not needed.

To exercise both capture paths and prove that idle captures are reused, run
`carrot run packages/player --example screen_cameras --locked -O0 -j1` with a
working WGPU provider. The example changes one visible scene object and checks
that both camera images update; it does not open a window or measure GPU speed.


## Curved world labels

```carrot,ignore
use sprout_game.Label

let marker = Label.new("Northern valley", 0.8).curved(90.0, 0.15)
```

A signed `bend` in degrees (-150 to 150) bends each shaped line along a circular
arc; positive lifts its center relative to its ends. `tracking` (-0.15 to 1 em)
adds space between shaped glyph clusters, preserving their visual order and the
shared transform of ligatures and combining marks. These fields are also present
in Studio's Label inspector. Zero values preserve the ordinary label. The label
keeps the height of its letters rather than squeezing them into a curved card.
Use `WorldMarker` for fixed projected size, facing, distance and overlap rules.

The native picture cache retains unchanged curved masks and invalidates only
styles or text that change. To bound pathological inputs, curved labels accept
up to 512 shaped glyphs, four million mask/output pixels and a 32 MiB retained
curve cache; a rejected label has a visible checker and diagnostic. This is a
circular-arc raster path (not an arbitrary spline, vector/SDF renderer, or a
reference-PC throughput claim). System-font shaping is used where available;
provider-free script limitations follow Carrot's fonts package.

Native regression commands (at the pinned Carrot toolchain):

```sh
carrot test packages/player/src/world_text.ct -O0 -j1
carrot run packages/player --example curved_world --locked -O0 -j1
```

The raster tests passed 2/2 on Linux x86-64. The real Stage-to-camera example
runs a game system that changes the authored label from flat to an arc with
tracking; software Vulkan (Mesa llvmpipe/WGPU) captured 860 changed pixels in
the 200×150 2D image and 233 in the 3D image, then reused both unchanged image
objects. These are native rendering correctness results, not physical-GPU or
full-frame speed measurements.
