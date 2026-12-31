# Seed Garden

A small, actual Sprout world game. Open it in Studio, or export the same
authored project as an HTML/Wasm archive:

```sh
sprout export web --project-root games/world-web-demo --output garden.zip
```

Extract the archive and serve it with a local static HTTP server. Focus the
garden and use WASD or the arrow keys to collect the three seeds. The world
positions, collection systems and score are in Carrot; the browser only
presents their Stage frames and sends input.

This example opts into `world-2d-v1`. Its deliberately narrow CPU Canvas2D
presentation supports visible planar cube (rectangle), sphere (ellipse) and
cone (triangle) primitive meshes, invisible objects, Node2D hierarchy, and an
active unsmoothed Camera2D, and Sprite2D with immutable selected PNG/QOI pixels,
layering, tint, filtering and mirrored movement. Transforms must have no X/Y rotation. Stable world
IDs travel as decimal strings, so spawning objects above JavaScript's safe
integer range doesn't alias them. Screens use the same accessible HTML host as
the screen-only profile. This is not a GPU renderer or a physics backend:
animated sprite sheets, tile maps, models, materials, lights, audio and Jolt remain unsupported
and must not silently disappear in a release.

Sprite textures must be portable `art/*.png` or `art/*.qoi` paths. The exporter
collects the actual references from all packaged scenes and prefabs, decodes
them with explicit bounds (512×512 and 1 MiB aggregate RGBA), and embeds their
exact pixels in the starting packet. A runtime texture choice can be added to
the `textures` list in the profile marker. No network image requests, arbitrary
file reads, or missing-texture placeholders occur in the browser. The tiny
gardener sprite is original artwork under the project MIT license.
