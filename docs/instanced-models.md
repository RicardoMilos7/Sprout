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

On exact-pin Linux Vulkan (llvmpipe), the tint check passed with identical
bytes at all 13,456 visible pixels: eight material batches became one.
GPU culling preserved those pixels. The standalone 50,000-instance fixture
used one GPU bucket, with 45.69 ms preparation including its fence and
80.98 ms median / 140.17 ms worst fenced frame over nine samples. This is
software rendering, not the reference PC target.

An animated character also shares geometry with copies of the same model
**at the same exact pose**. Keeping the same clip, playback settings, time
and fade settings lets the player deform one mesh and draw it from many
transforms. For a crowd, use a small number of intentionally staggered phases
instead of a different floating-point time for every far-away character.
Different phases or live fades keep separate streams so characters do not
snap into one another's animation. The engine does not yet automatically
reduce the animation rate for distant objects.

```sh
SPROUT_SKIN_INSTANCES=1 carrot run games/skin-demo --locked --release -j1
```

On Linux Vulkan (llvmpipe), the synthetic shared-pose fixture rendered all
10,000 animated instances in one color draw with one skin dispatch each
frame. The pose change changed 65,320 pixels. The fenced renderer time was
14.12 ms median / 138.37 ms worst over nine samples. This is a shared-geometry
GPU fixture, not a physical 60 FPS claim for Studio or an exported game.
