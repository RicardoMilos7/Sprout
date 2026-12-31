# sprout_asset_import

Optional Carrot build-time/background codecs for Sprout. The portable runtime
and shipping packs depend on [sprout_assets](../assets/README.md), **not**
on this package. The source adapters use official Carrot packages, never a
shell converter or URL downloaded by an importer.

- `kind rgba8`: official `images.decode_with_limits`; RGB/gray conversions
  produce canonical RGBA8. Decode limits apply before the RGBA conversion.
- `kind pcm16`: bounded ordinary RIFF/WAVE PCM 8/16/24/32 or float32 at
  8–192 kHz, 1–8 channels. Framing, alignment and sample counts are checked
  before official `audio.decode_wav`; output is signed interleaved PCM16.
  Compressed and extensible WAV are not silently reinterpreted.
- `kind mesh`: static GLB 2.0 with embedded buffers, through the official
  `gltf` package. A file with only positions and material factors cooks to
  SMH1, byte for byte as before. A file with normals, UVs or textures cooks to
  SMH2 (see below). Skins, animations and external URIs are refused; load
  an animated file with `import_character` (see below).

An SMH2/SMH3/SMH4 model keeps indices, normals, tangents, one UV set per material,
metallic-roughness factors, alpha modes, sampler settings and decoded RGBA8
images:

- **Transforms:** every instance is baked into scene space. Normals use the
  inverse transpose, tangents the matrix itself. A mirroring transform reverses
  the winding and the tangent handedness.
- **Missing normals:** computed flat per face, as glTF asks.
- **Vertex tint:** COLOR_0 retains linear RGBA, including alpha in masked and
  blended surfaces. SMH3 adds per-vertex tint when needed; uncolored legacy
  SMH2 bytes are unchanged and render with white tint. The renderer consumes
  the first standard glTF color set.
- **Images:** stored once each, however many materials share them.
- **Material extensions:** SMH4 retains an unlit flag and each map's own
  UV transform (scale, rotation, offset) plus its effective authored set.
  A material may share one coordinate stream, including different set indices
  whose coordinates match exactly. Distinct coordinate streams on the same
  primitive still fail explicitly rather than being sampled incorrectly.
  Color, normal, mask, shadow and secondary base-map sampling use the map's
  transform; the normal-map tangent derivatives use the linear portion.
  Earlier SMH2 and SMH3 artifacts have identity transforms and lit materials.
- **Limits:** 4,096 parts, 1,024 materials, 128 images and 8 MiB for the whole
  artifact, *including decoded pixels*. A 1024×1024 image is 4 MiB, so larger
  textures need to be separate `rgba8` assets for now.

## Project model files

For a project model, use `ModelSource.read(project, "art/tree.gltf")`. This
opens a GLB or JSON glTF and its declared local buffer and image files. No
network fetching, absolute paths, parent traversal or paths resolving
outside the project are permitted. The JSON header is limited to 1 MiB,
the source to 34 MiB, and at most 128 external files totaling 64 MiB can
be read. Use `source.model(room)` or `source.character(room)`.
The existing byte-only APIs remain usable for embedded models.

```carrot
use sprout_asset_import.ModelSource

let source = ModelSource.read("my-project", "art/tree.gltf")?
let model = source.model(16 * 1024 * 1024)?
```

`model_dependencies` reads only the bounded JSON header and validates the
referenced local files for packaging; it does not decode images or load
binary geometry. `model_codec_requirements` uses that same secure bounded
header read to identify required Draco/Basis codecs without opening sidecars
or loading a native decoder. The live model loader watches each sidecar's size and
modification time and reloads the model when a sidecar changes or appears.
For the existing standalone cooked asset recipe, embedded GLB remains the
supported format. Imported compressed geometry is decoded by the pinned official glTF package.
Required and optional `EXT_meshopt_compression` and `KHR_draco_mesh_compression`
objects survive the local path adapter. Native Draco uses Carrot's compatible
installed provider; a required model without it fails rather than silently
using different geometry. The official images package also reads UASTC/ETC1S
`KHR_texture_basisu` textures through the configured native KTX Software
library. Optional Basis textures select their PNG/JPEG fallback when that
provider is absent. Required provider-dependent assets fail with the decoder
diagnostic; install the matching provider or re-export without compression.
Sprout cooks RGBA level-zero pixels and generates its runtime mip chain.
Unknown optional metadata is skipped with nonfatal notices, exposed through
`source.warnings()` and the live model log. Supported emissive-strength
materials retain their linear HDR emission.
The pinned decoder still limits the model to 100,000 triangles, 300,000
vertices, 4,096 nodes and 32 MiB of loaded geometry buffers.

## Characters

`import_character(data, room)` reads a GLB with skins, morph targets and
animations through the official `gltf` package. The `Character` has the model,
its skeleton, the joints and weights of every corner, and its clips as
`RigClip` of [sprout_animation](../animation/README.md):

- `find("Hop")` gives a clip, `pose(clip, time)` the joints and morph weights
  at a time, and `rest()` the pose without a clip.
- `CharacterPose.blend(&other, part)` fades from one pose to another.
- `palette(&pose)` gives the joint matrices for the GPU.

The tests compare every corner of three files, at several times of each clip,
with the official loader's own sampler. Damaged files give an error.

Use `cook_source(raw)` for eager command-line conversion. To let the cache
avoid the expensive decode, call `defer_source(raw)` or use `read_source`
with `AssetLoader.submit_with`:

```carrot
use sprout_asset_import.read_source
use sprout_assets.{AssetError, Source}

loader.submit_with(&store, files, Option.Some(cache),
    |path: str|: Result<Source, AssetError> { read_source(path) })?
```

Cooked SRG1/SAU1/SMH1 inputs pass through, then the core importer checks their
layout at publication. The versioned mesh recipe `sprout-official-media/3` (image/audio remain
`sprout-official-media/1`) and original source digest participate in dependency and cache invalidation;
changing converter behavior requires bumping the recipe.

Run actual fixtures, including byte-exact PNG pixels, signed WAVE samples and
static GLB positions, plus truncated-input coverage:

```sh
carrot test packages/asset_import --lib --locked
carrot test packages/asset_import --lib --locked --release
```

The [fixture recipe and provenance](src/fixtures/README.md) are included.

## Authored component scenes are a separate format

The catalog's lightweight `scene` and `prefab` formats describe entity and
asset links, not arbitrary serialized ECS component records. To import the
authoring system's actual versioned JSON, give it a `text` sidecar and
explicitly choose the component-scene converter:

```carrot
use sprout_asset_import.{defer_authoring, materialize_authoring}
use sprout_assets.{AssetStore, Source}

// source: owned bytes + stable sidecar; for example, Source.new(...) from a host.
fn install(store: &mut AssetStore, source: Source) {
    let id = source.meta.id()
    let _ = store.import(defer_authoring(source).unwrap()).unwrap()
    let h = store.acquire(id).unwrap()
    let instance = materialize_authoring(store.get(&h).unwrap(), 256).unwrap()
    println("{}", instance.snapshot().unwrap())
}
```

`canonical_authoring(text)` returns detailed `CommandError` paths. It uses
the command package's registry, v1 migration and canonical v2 serializer;
no second schema or file-reference loader is involved. A successful import
stores a distinct `SAJ2\n` envelope and deterministic v2 JSON. A pack or
disk cache never bypasses `decode_authoring`'s envelope, ID, schema and
canonical-byte validation. `materialize_authoring` creates a **new** ECS
world off-frame; malformed input cannot partially overwrite an existing
world. Component paths are checked by the registered schema, not treated
as operating-system paths. The current component registry covers the
scene package's supported records, not arbitrary game or future schemas.
