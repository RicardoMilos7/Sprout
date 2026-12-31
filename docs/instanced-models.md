# Large model populations

An ordinary `Model3D` node can share a model and its imported materials with
thousands of objects. Set the objects' usual colors in Studio or through
`Look.color` in a game; do not make a material per color. The raster player
packs a separate RGB tint for every instance, while each part uses the
shared model and its imported material. This works for native game windows
and Studio's game view, including the GPU frustum-culling path.

The tint occupies the reserved lane of the existing 144-byte instance record.
It changes only base RGB, not opacity, material maps, roughness or emissive
light. With the default imported material the player prepares each still
model's draw resources once per rebuilt scene and reuses them for subsequent
instances. A scene can submit up to 60,000 model surfaces, not 60,000
arbitrarily multi-surface files. Other draws have their own scene budgets.

Some draws have to stay separate. Transparent surfaces are sorted for visual
correctness. Different geometry or distinct material overrides form separate
buckets. Project shader bindings and traced-light material tables still
carry their original colors. Reusing the same imported asset is the best
way to get one batch for a crowd with lots of colors.

## Verify the renderer

```sh
SPROUT_INSTANCE_TINT_ONLY=1 carrot run games/mesh-demo --locked --release -j1
carrot test packages/render3d --locked --lib 'independent model tints'
```

The first command compares actual lit RGBA output from eight separate materials
with the same objects from one material, checks the GPU-culling path keeps the
tints, then reports a 50,000-instance one-bucket submission. The second tests
packing, material grouping and the unchanged payload size. These checks do
not establish 60 FPS for a full native game on the reference PC. That needs
time spent in a game hosting the imported assets and measuring physical
presentation at target settings, including animated models and the editor.
