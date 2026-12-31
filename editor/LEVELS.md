# Tile level authoring

`sprout_editor.LevelDocument` is the project adapter for the existing
`sprout_level2d.LevelSession` command journal. The editor, CLI and remote
command layer use the same validated brush, stamp, flood, palette/layer and
layout mutations. The adapter adds dirty/revision tracking, gestures, and
project persistence; it does not keep a second tile simulation or undo data.

## Open and save a project level

`LevelProject.open(root)` opens the canonical project directory and uses the
original `level.sprout.json`. Pass `file: "levels/highland.sprout.json"` to an
existing directory in that project to work on another level. `load()` returns
`None` when the selected file is absent, or a validated document with clean
history when present. A malformed file or an invalid path is an error, never
replaced with an empty level. Use `new_default()` explicitly to create a dirty
in-memory 24×16 rectangular grid with four actual palette entries referencing
a 4×1 32-pixel atlas, or `create(data)` with your own validated level.

`prepare_save()` captures the exact file name, owned durable `LevelData` and
the current revision. The worker's `publish()` validates and serializes that
snapshot, compares the expected on-disk bytes, then atomically syncs and
publishes in the file's own directory. A receipt passed to
`mark_saved(&receipt)` can only acknowledge that document and only the
submitted revision. If a newer write arrives first, an older queued save
cannot overwrite it even when the newer save wrote identical bytes.
`Busy` means a cooperative writer holds the advisory lock.

`files()` lists bounded visible level candidates without following links.
`duplicate()`, `rename()`, and `delete()` require the exact saved digest
of a valid level. Copy and rename never overwrite the destination. Rename
publishes the new name before removing the old one; if removal fails both
complete copies remain. None of these calls edit or unlink a scene or follow
a link out of the project. As with other portable project IO, a hostile
concurrent OS process is outside the cooperative lock protocol.

Recovery is also keyed by the project-relative name. After 1.5 seconds without
an edit, each dirty open level publishes one durable draft under
`.sprout-level-drafts/` without touching the saved file. A draft is offered
only when its saved base still matches; recovery installs a dirty document with
a fresh undo history, not the undo journal from a dead process. An external save
never gets overwritten by recovery. A successful explicit level save supersedes
its matching draft; undo back to the saved revision or an explicit discard
retires it and rejects older queued worker writes. Retiring one level leaves
other open levels' drafts untouched. The local `.sprout-level.lock` and
`.sprout-level-drafts/` are ignored in Git.

For headless command use, `level.load` takes either `snapshot` text or
`{"path":"levels/highland.sprout.json"}`. Path loading returns the exact
`sha256` for `level.save` with the same `path` and a matching `replaces`
value. Reads and writes go through the project's contained path checks.

## Viewport coordinate contract

The tile pane uses integer **pane-local** pixels: top-left pane origin,
positive X right, positive Y down. The host converts Radish logical or device
coordinates into the same integer units in which it draws geometry.
`LevelViewport.new(doc.level(), width, height)` starts the camera at the
actual minimum lattice footprint, including negative X for diamond grids.
Tile (0,0) is a **centre** in the existing `Grid` contract, not its top-left
corner. `pick` converts via the official rational `View2D.world_pixel` and
`Grid.pick`; shared edges retain the existing lower-row/lower-column tie
break. Negative world pixels and all three supported grid shapes work.
Layer parallax modifies the same effective camera for painting and drawing.
Hidden or opacity-zero layers are excluded, and the brush controller refuses
to edit locked layers.

- `pick_tile(level, layer, point)` returns the actual tile ID (including 0
  for an empty cell), or `None` for an outside pane/level sample.
- `visible_tiles(level, layer, tick)` emits row-major, conservatively visible
  cell candidates with real screen centres, convex polygon vertices, screen
  bounds, IDs, terrain/animation frame and the corresponding atlas slice.
  The host draws these in the actual level's `draw_order`, clipping to its
  pane. Empty cells are included for grid drawing. The inverse-lattice
  candidate range avoids scanning the whole level when zoomed into a corner;
  the exclusive screen edge includes the complete last pixel's world bucket
  even at extreme zoom-out.
- `zoom_at(point, num, den)` preserves the cursor's integer world pixel;
  `pan_screen(delta)` scrolls the camera in positive/negative world space.
  Pass a consistent captured start view for a pointer drag, not separately
  quantized subpixel deltas. `set_view` and `resize` are checked.

## Tiles from a picture, and what is solid

`LevelEdit.SetSheet(Sheet { width, height, blank })` follows a picture that was drawn on or
made larger: it sets the size of the sheet and adds a tile for each part that no tile shows
yet, but not for those in `blank`. Tiles keep their numbers. It is one undo step, and
`set_sheet` on the command line and over RPC.

`TileDef.solid(grid, atlas)` says how a tile stops others: `Open`, `Full`, `OneWay`,
`RiseRight`, `RiseLeft`, or `Own` for any other outline. `TileDef.made(way, grid, atlas)`
is the tile with that shape, to give to `LevelEdit.DefineTile`. An outline is in pixels of
the tile's picture, and `one_way` makes it hold up only what comes from above.

## The parts of the level pane

In Studio, **Tile map → Manage level files** opens the file controls. Type an
existing project-relative level name, choose one of the files listed, or
create a new one. Double-click a TileMap in the scene hierarchy to open its
level. Up to 16 levels can be open at once; each tab has its own edit history,
dirty marker, and crash recovery draft. Only saved tabs can be closed or have
their file renamed, copied or deleted. A delete asks again. Rename changes
the file name; use the TileMap Inspector to point existing nodes to the new
path. Before **Play**, Studio asks whether to save every open edited level,
rather than running against an older file unseen by the editor.

Studio's **Tile map** pane has four parts. Each change is one command of the level and one
step to undo, and `sprout remote` and the command line take the same commands.

- **Paint**: brush, eraser, fill and picker on the chosen layer. The other layers show
  fainter behind and in front of it. A new level has square, diamond or hexagonal cells, and cuts
  its tiles from the picture of the scene's tile map: their size, the edge around them
  and the gap between them can be chosen.
- **Tile** (`define_tile`): drag the corners of the outline that is solid, or press beside
  it for a new corner; the pivot; the pictures of an animation and its speed in ticks of
  1/60 second; other looks, chosen by place; and the terrain with a picture for each way
  that the same terrain lies around it. *All neighbours from this part* takes 16 parts of
  the picture in a row, or 64 for hexagons: add 1 for right, 2 down, 4 left and 8 up
  (hexagons: right, down right, down left, left, up left, up right).
- **Layers** (`put_layer`, `drop_layer`): order, name, opacity, and how fast a layer moves
  with the view, for far hills or near leaves. A deleted layer comes back with its cells.
- **Map** (`set_layout`): guides, lights and walls for the light. Drag them, or type where
  they go; they keep to the grid, and to a guide that is near. *Walls from solid tiles*
  makes few boxes out of the solid tiles of a layer with square cells. *Show the light*
  darkens the map, and *Screen* frames what a device shows of the level at its scale, with
  the safe part inside.

Positions on the map are pixels of the level from the **middle** of its first cell. The 2D
scene view and the game add each light over the picture, up to its walls: `light_reach` is
the outline of what a light reaches, and `sample_light` the light at one pixel. A light does
not darken the rest of a level.

## Brush commands and undo

On press, `LevelStroke.begin(&doc, view, layer, tile, radius, point)` returns
an optional captured stroke. Tile 0 erases. Accumulate ordered pointer
samples using `stroke.sample(&doc, view, point)`; `cells()` exposes preview
centres. Sparse moves get a deterministic connected centre-to-centre path:
rect/diamond use a four-connected grid path, hex uses exact rational axial
cube rounding. This is a connected paint path, not a claim to enumerate all
infinitesimal world-polygon boundary contacts. A pointer leaving the pane or
level ends its current segment; re-entry starts another segment without
bridging the intervening gap. The source `Brush` command defines the radius
footprint (a square in logical cell coordinates), including clipping at the
level edges.

On release, consume `stroke.finish(&mut doc, view)`. Up to the source brush
limit of 2,048 unique centres become **one** real `LevelEdit.Brush`, so one
Undo restores its complete inverse delta. A failed, cancelled, oversized or
stale gesture commits no cells. A changed viewport/document/interaction
revision invalidates the capture, even if an undo subsequently revisits the
old saved revision. Draw/erase previews do not mutate the level. Flood, stamp,
terrain rules, palette or layer settings can also invoke `doc.execute` with
the existing typed commands or `doc.dispatch(method, JSON)` with the same
reflected wire schemas used by the CLI and RPC.

## Verification

```sh
carrot check editor --tests --locked
carrot lint editor --deny-warnings
carrot test editor --locked
carrot test editor --locked --release
```

Tests use real temporary project files, owned worker saves, exact save
acknowledgments, malformed/oversized/external file rejection, ordered gesture
cancellation, grid and layer mapping, and one-command undo/redo. Named-level
tests also cover independent drafts, clean-undo retirement against queued
writes, multiple open dirty tabs across restart, and discarding only one saved
level's recovery. They do not claim physical desktop pointer/device testing.
