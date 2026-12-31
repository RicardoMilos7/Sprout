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
3D presentation of your level.
