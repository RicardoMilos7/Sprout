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
active unsmoothed Camera2D. Transforms must have no X/Y rotation. Stable world
IDs travel as decimal strings, so spawning objects above JavaScript's safe
integer range doesn't alias them. Screens use the same accessible HTML host as
the screen-only profile. This is not a GPU renderer or a physics backend:
sprites, tile maps, models, materials, lights, audio and Jolt remain unsupported
and must not silently disappear in a release.
