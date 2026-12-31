# sprout_assets

An asset has three different identities. **AssetId** is a persisted UUID that
survives moving the source and its sidecar. An **import key** is a SHA-256 digest
of the source bytes, asset kind, versioned import recipe and the IDs and keys
of its dependencies. An **AssetHandle** is a runtime reference from one store:
read through it to see the newest successfully published artifact. Never save
slots, content hashes or absolute filenames in place of asset IDs.

## Import and read

Place a plain-text sidecar next to the file: `paddle.srg.sproutmeta`, not a
second copy under a different name. Generate an ID once with
`AssetId.generate()`. Keep the sidecar in version control.

```text
sprout-meta 1
id 67e55044-10b1-426f-9247-bb680e5fe0c8
kind rgba8
source Original Sprout Pong palette
license CC0-1.0
```

Append one `dep UUID` line per dependency. Source credit and license are
required; they survive packing and appear through `store.meta(id)`. A new
source with a reused ID at a different path is rejected. After renaming **both**
files, call `store.relocate(id, new_path)` before reimporting, then do an
ordinary reload. No API guesses identity from filename or edits the filesystem
on a frame.

```carrot
use sprout_assets.AssetStore
use sprout_asset_io.read_source

fn main() {
    // Setup/build tool: this convenience path intentionally performs I/O.
    let source = read_source("paddle.srg").unwrap()
    let id = source.meta.id()
    let mut store = AssetStore.new(8 * 1024 * 1024).unwrap()
    let _ = store.import(source).unwrap()
    let handle = store.acquire(id).unwrap()
    let texture = store.get(&handle).unwrap().texture().unwrap()
    println("{}x{}: {} RGBA bytes", texture.width, texture.height, texture.pixels.len())
}
```

`get` is an O(1) checked lookup: it never takes a file lock, performs I/O,
or rebuilds an asset. Cloning a handle pins that asset and its transitive
dependencies. Dropping handles releases those references. Call `evict_unused()`
at a maintenance boundary to reclaim unreachable payloads; metadata remains
for future loads. `snapshot(&handle)` can deliberately retain old immutable
bytes after reload; memory retained by external snapshots is outside the store's
resident-byte total. A new import exceeding the configured budget fails without
removing the old version.

## Cold, warm and background imports

`store.prepare(sources)` validates and sorts dependencies off the live catalog;
`publish(prepared)` swaps the complete revision, or rejects stale work. Use
`store.capture()` to hand the same operation to a worker. Missing dependencies,
cycles and invalid typed payloads are ordinary errors. A failed batch never
overwrites an old snapshot or partially installs a new one. Current source
importers keep child **IDs**, not inlined child pixels; a changed child rekeys
all dependents even if a parent's own cooked byte buffer can be shared.

```carrot
use sprout_assets.AssetStore
use sprout_asset_io.{AssetLoader, DiskCache}

// In setup, create one pool and an optional local cache.
let mut loader = AssetLoader.new(2, 4).unwrap()
let cache = DiskCache.open(".sprout/cache").unwrap()
let store = AssetStore.new(32 * 1024 * 1024).unwrap()
let files = List<String>.from(["paddle.srg".to_string()])
loader.submit(&store, files, Option.Some(cache)).unwrap()
```

At a frame boundary, `loader.poll(&mut store)` is nonblocking:
`None` means pending, `Some(Ok(report))` means a complete revision published.
`QueueFull` and `Stale` are recoverable; retry against the latest catalog.
Do not spin on `poll` in a game frame. Pass files whose dependencies are
already resident, or submit the whole closure. Submit changed files from an
editor/OS file watcher; the store itself does not scan directories.
`shutdown()` may wait for workers, so use it during teardown. The native
loader is not a browser fetch API; browser hosts should supply bytes asynchronously
and then use `Source.new` / `Pack.open` on those bytes.

Verified persistent-cache records include the typed kind, key, payload size
and a whole-record SHA-256. Temporary files in the destination directory are
published by atomic replacement. A corrupt cache entry is rejected, not used
or treated as a successful hit; clear the affected file and retry. This is
integrity checking, not an authenticity signature for untrusted publishers.

## Formats and hard bounds

| kind | Data returned to a game |
|---|---|
| `bytes` | Explicit opaque bytes, never an unknown-format fallback |
| `text`, `wgsl` | UTF-8, no NUL, normalized LF; WGSL validation still belongs to the GPU backend |
| `rgba8` | `texture()`: SRG1 + LE width/height + tightly packed row-major RGBA8 |
| `mesh` | `static_mesh()`: SMH1 + LE triangle count + 13 LE f32/triangle (3 positions and linear RGBA); nonfinite values rejected |
| `mesh` (authored) | `model()`: SMH2–SMH5 indexed vertices with normals, tangents, UVs and optional linear RGBA, parts, material maps with independent UV charts/transforms, and RGBA8 images; every count, index and byte length is checked. SMH5 `secondary_uvs(vertex)` returns metal/roughness, normal, occlusion and emission pairs; older layouts return their shared primary UV. `static_mesh()` also reads it as positions and base colors |
| `pcm16` | `audio()`: SAU1 + LE rate/channels/frames + interleaved little-endian i16 samples |
| `scene`, `prefab` | Versioned text below, with checked entity parentage and declared asset IDs |

The [optional source adapter](../asset_import/README.md) natively converts
image assets, WAV sound and static embedded-buffer GLB into those formats;
shipped games do not need to link the offline codecs. No modern skinned
animation, shader compiler, audio mixer or complete 3D resource pipeline is
implied by these interchange types.

Live project models (`.glb`, or `.gltf` with local sidecars) are read directly by
`sprout_asset_import.ModelSource` with its single `ModelReadLimits` profile and are not limited
to the 8 MiB cooked AssetStore payload above; see
[project model files](../asset_import/README.md#project-model-files).

Limits per operation: 512 catalog records, 64 dependencies per record, 16 KiB
sidecar, 8 MiB per source or runtime payload, 32 MiB for a batch or pack.
Scene text is limited to 1 MiB and 1,024 entities. Texture dimensions are
at most 4,096 by 4,096 within the byte cap; audio is 1–8 channels at
8–192 kHz. A bounded worker pool and pending queue reject excess demand.

## Versioned text and shipping packs

Scene or prefab v2 uses a header and newline-delimited tab-separated records:
`node<TAB>UUID<TAB>parent-or--<TAB>display name` and `asset<TAB>UUID`.
Each mentioned asset must appear in the sidecar dependencies. Comments start
with `#`. Missing parents and cycles are errors, including forward references.
Version 1 uses `object<TAB>UUID<TAB>display name`, whose parent is absent;
loading migrates, and encoding writes v2. This does not serialize arbitrary
components; use Sprout's separate reflection/scene layer for component schemas.

`Pack.build(&store, requested_ids)` emits the sorted transitive closure,
sidecars and normalized runtime data. `Pack.open(bytes)?.mount(&mut store)`
uses exactly the same asset IDs and existing handles as loose assets; it never
extracts files. Reading validates lengths and integrity; mounting validates
the graph and publishes atomically. Pack hashes detect corruption, not
unauthorized authors.

```sh
carrot test packages/assets --lib --locked
carrot test packages/assets --lib --locked --release
carrot test packages/asset_io --lib --locked
```

See the [native write-to-handle latency benchmark](../../games/asset-reload-bench/README.md) for measured texture+shader hot-reload timings and scope.
