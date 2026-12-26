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
- `kind mesh`: static GLB 2.0 with embedded buffers through official `gltf.load`.
  It writes triangle positions and linear color; it does not import skins,
  animations, arbitrary external URIs or a material-texture graph.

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
layout at publication. The versioned `sprout-official-media/1` recipe and
original source digest participate in dependency and cache invalidation;
changing converter behavior requires bumping the recipe.

Run actual fixtures, including byte-exact PNG pixels, signed WAVE samples and
static GLB positions, plus truncated-input coverage:

```sh
carrot test packages/asset_import --lib --locked
carrot test packages/asset_import --lib --locked --release
```

The [fixture recipe and provenance](src/fixtures/README.md) are included.
