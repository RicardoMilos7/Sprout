These original synthetic fixtures were generated for Sprout and are dedicated
to the public domain under CC0-1.0. No third-party models, recordings or images
were used. Recreate them with `python3 make.py` in this directory.

- `paddle.png`: two known RGBA pixels; `paddle-edited.png` changes the first red channel from 255 to 23.
- `tick.wav`: four PCM16 samples, mono at 16 kHz. A numeric test signal, not music.
- `triangle.glb`: one static triangle with three positions in an embedded buffer.
- `rich.glb`: one triangle with normals, UVs and an embedded 2×2 PNG base-color map.
- `model.glb`: indexed quads placed by a rotated and a mirrored node, sharing one cut-out image.
- `animated-translation.glb`: original leaf triangle; one linear node moves from x=0 to x=2 in one second.
- `animated-skin-morph.glb`: the same geometry with one joint and one morph. At t=0.5 the top vertex is at (1, 1.25, 0) in world space; at t=1 it is at (2, 1.5, 0). The default inverse bind is the identity.

- `sapling.glb`: an original character. A stem of three joints, leaves with a morph target, a hat on a node with a matrix, and the clips Sway, Hop and Wave.

The animated models are original CC0-1.0; rebuild the first two with `python3 animated.py` and the sapling with `python3 sapling.py`.

The `upstream/` fixtures were copied byte-for-byte from Carrot's original
glTF fixture corpus at commit `46770beb526bb20bfa7976a1c317b33d1c7c1755`.
See [the upstream fixture recipes and provenance](https://github.com/RicardoMilos7/carrot/tree/46770beb526bb20bfa7976a1c317b33d1c7c1755/packages/gltf/src/fixtures).
They use original CC0 geometry and Khronos-generated ETC1S/UASTC reference
textures; reference pixels were independently decoded with KTX Software.
The native Draco library is an optional dependency of the reader, not
embedded binary code in these fixtures.
`upstream/colors-alpha.glb` is the same original CC0 `colors.glb` with
the consecutive COLOR_0 and COLOR_1 accessor numbers exchanged in the GLB
JSON, making the real normalized U8 RGBA stream the standard base-color tint
and coverage source. The binary payload is unchanged.

`upstream/material-extensions.glb` is the original upstream CC0 fixture:
five independent UV transforms (including an equivalent second UV set),
linear HDR emission and a separate alpha-mask unlit material, with unknown
optional extension metadata mixed into the container.

The seven GLBs in `../../fuzz/corpus/gltf_bytes/` are byte-identical copies
of these fixtures: `triangle.glb`, `rich.glb`, and the five files of the same
name in `upstream/` (basis-required, colors-alpha, draco-flat,
material-extensions, meshopt-triangles). They retain CC0-1.0 provenance.
The other corpus entries are synthetic bytes, not third-party media.

`upstream/distinct-uv.glb` is a valid CC0 extension of the material fixture,
generated with `python packages/asset_import/src/fixtures/distinct_uv.py`.
All five material maps have distinct authored coordinate channels; base uses
texture-transform override TEXCOORD_1, metallic/roughness uses TEXCOORD_0,
normal/occlusion/emission use 2/3/4. Tests require SMH5 raw coordinates and
source-set metadata to round-trip independently. Older equal-stream fixtures
remain SMH4.
