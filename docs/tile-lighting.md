# Make light-blocking walls from a tile layer

In Studio's **Level** tools, select the layer with your full solid tiles, then
choose **Walls from solid tiles**. It works with square, diamond, and hexagonal
grids. Rectangular patches become simple quads in their own lattice. Adjacent
hexagons become short, exact strips. Open cells, holes, one-way platforms,
and slopes are not filled. You can inspect and edit the resulting wall
polygons like any other light wall.

The editor replaces the current layout wall list only after generation
succeeds. It retains that list if generation would exceed the 256-wall
budget. For a very fragmented layer, simplify the solids or author the most
important light walls by hand. A successful edit is undoable and the saved
polygons are consumed by the ordinary light preview and game visibility
code, without a separate hex or diamond shader.

```sh
carrot test packages/level2d --locked --lib 'tile shadow wall'
```

The native geometry tests compare over 48,000 light samples on the three grids
with independently made per-cell polygons and check long strips and bounded
failure. This checks light blocking, not physical GPU frame pacing or the
separate scene ambient-light feature.

## Collision thickness for 3D games

`TileMap.depth_3d` defaults to zero, which keeps the existing XY solver.
For a 3D scene, set it to a positive number (for example 2.0 metres) in the
inspector or in game code. The solid outlines of square, diamond and hexagonal
cells become closed static prisms, centered along local Z; scale and rotation
come from the map's world transform. A painted hole stays empty. This also
works with grid-aligned side-view 3D gameplay: rotate the map to place it on
another plane. Its optional Collider still specifies layers, masks and sensors.

Changing depth, editing tiles or scaling rebuilds the collision source; moving
a map without changing its shape uses a static-body transform. 3D meshes are
bounded to 262,144 points and triangles per map. One-way platforms are planar
only; a 3D map containing one is rejected with a conversion diagnostic, not
silently made solid. Keep the existing 2D tile drawing separately from the
3D presentation of your level. The exact pinned Linux native Jolt Release tests
`3D tile prisms preserve holes, reflection, masks, and old geometry on refusal`
and `3D painted tiles hold a ball and a dug hole releases it` both passed (one
focused test each). This is a real physics execution, not a physical display
run or a claim about other native platforms.

## Set a base light for a night or cave

Add an **AmbientLight2D** node to the scene and set its **Base light**. It
lights the 2D world everywhere: 1 is full strength and 0 is dark. Its object
color tints the light. The game's UI stays as bright as before. In a system,
change `AmbientLight2D.energy` and the ambient entity's `Look.color`, just
as you change other component fields.

Local lamps add light on top of that base, then the combined illumination
multiplies the scene's existing colors. A lamp reveals the art under it
instead of drawing a flat colored overlay; tile-light visibility fans
still stop at saved walls. The first active ambient node is used. Without
one the game keeps its old additive-only lighting, so existing scenes do
not darken on upgrade.

```sh
SPROUT_AMBIENT_ONLY=1 carrot run games/mesh-demo --locked --release -j1
```

This offscreen check compares the actual scene pixels under a white base,
a tinted dark base with a bright lamp, and a resized mask. The Level2D
geometry tests above separately verify the light wall boundaries.

On exact-pin Linux Vulkan (llvmpipe), the ambient oracle matched all
2,048 lamp/night pixels and all 544 dark pixels after resize. Full-brightness
lighting left RGB unchanged, and the multiplication pass preserved transparent
coverage. This is pixel-level GPU evidence; the standalone check does not
exercise a physical window or measure full-game frame pacing.

## Put a tile map between ordinary 2D shapes

`TileMap.layer` below zero stays behind ordinary shapes; above zero it stays
in the foreground. At layer zero a map now follows its authored Z: a map at
Z=0 covers a shape at Z=-2 but is covered by one at Z=2. At equal Z maps
precede ordinary shapes, preserving the default ground appearance. Within
that tie, canonical scene order is stable. Sprites and custom shader layers
retain their established negative/foreground behavior.

The native shared 2D painter and Studio's diagnostic CPU canvas now traverse
this same map order. In the native renderer adjacent shape and tile runs
batch together, with the original single ordinary-shape batch retained for
scenes without zero-layer maps. Geometry limits, tile atlas semantics and
selection logic are otherwise unchanged. The CPU canvas remains an
approximate art preview for rotated sprites and shader materials.

```sh
carrot test packages/level2d --locked --release 'maps straddle ordinary shapes'
carrot run packages/player --example tile_depth --locked --release -j1
```

The exact-pin native Level2D suite passed 14/14, including the independent
negative/zero/positive layer and depth order assertions; its strict lint and
Player/Studio test source checks passed. The tracked GPU oracle checks six
exact colored interior pixels through the real Flat painter on three layers.
Its source check passed; no native full Player executable or physical display
run was obtained on this constrained build host.
