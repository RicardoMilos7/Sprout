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
