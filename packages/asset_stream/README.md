# sprout_asset_stream

Dependency-aware, prioritized, budget-bounded background asset streaming queues
for textures, meshes, animation, and audio in Sprout.

The package contains zero `unsafe` code and uses only the Carrot standard
library and official `crypto` package (`crypto.sha256`,
`crypto.constant_time_eq`).

## Asset & Texture Streaming Design Note

Background streaming decouples disk/network latency and CPU decode cost from
the render loop so late, missing, or corrupt content never stalls a frame:

- **Priority promotion**: Each request carries a `u8` priority (`255` highest).
  When a high-priority asset depends on a lower-priority asset—regardless of
  enqueue order—the dependency's `effective_priority` is transitively promoted
  to at least the requester's priority so critical assets are never starved by
  their own dependencies.
- **Dependency DAG ordering**: `enqueue` rejects self-dependencies and any edge
  that would introduce a cycle. Tie-breaking ranks dependencies above their
  dependents by active dependency depth, and the upload stage promotes an asset
  to `Resident` only after every declared dependency is already `Resident`.
- **Mip / proxy fallback while in flight**: Callers bind `resolve_asset(id)`
  instead of blocking on residency. While an asset is `Pending`, `InFlight`,
  `FallbackProxy`, or `Corrupt`, `resolve_asset` returns `fallback_proxy_id`
  (such as a low-resolution mip, stand-in mesh, or silent clip), swapping
  atomically to the full asset once `Resident`.
- **Per-frame upload byte budgets**: `StreamConfig` caps concurrent background
  reads (`max_concurrent_io`), per-frame decode/verification work
  (`max_decode_per_frame`), and per-frame GPU/memory upload bytes
  (`max_upload_bytes_per_frame`). Verified assets larger than a single frame's
  budget upload progressively across consecutive ticks without exceeding the
  cap or starving.
- **Zero-blocking render-thread decoupling**: `StreamChunkSource.poll_io` is
  strictly non-blocking (`Pending` / `Ready(bytes)` / `IoError(msg)`). All
  pipeline stages run deterministically inside `tick(source, tick)` with full
  integrity verification via `crypto.sha256` and `crypto.constant_time_eq`
  before upload; corrupt payloads transition cleanly to `StreamState.Corrupt`,
  keep the fallback proxy active, and increment `corrupt_count`.
- **Deterministic cancellation and residency release**: `cancel(asset_id)`
  immediately releases any in-flight I/O slot and staged bytes.
  `release(asset_id)` unloads a resident asset and decrements `resident_count`
  and `resident_bytes` cleanly back to `0`.

## API Overview (`src/queue.ct`)

- `StreamAssetKind` — `Texture`, `Mesh`, `Animation`, `Audio`.
- `StreamState` — `Pending`, `InFlight`, `FallbackProxy`, `Resident`,
  `Canceled`, `Corrupt`.
- `StreamRequest` — asset ID, kind, priority, expected SHA-256 hex digest,
  dependencies, and optional fallback proxy ID.
- `StreamConfig` — `max_concurrent_io`, `max_decode_per_frame`,
  `max_upload_bytes_per_frame`.
- `StreamChunkSource` / `IoPollResult` — non-blocking I/O polling interface.
  A source that hashed the bytes on its own thread returns `Hashed`; the queue
  then only compares the digest.
- `DiskSource` — files by asset ID, read and hashed by background threads.
- `StreamSink` — receives each asset's verified bytes when it becomes resident.
- `AssetStreamQueue` — `new`, `enqueue`, `promote_priority`, `tick`, `tick_into`,
  `resolve_asset`, `state_of`, `effective_priority`, `last_error`, `cancel`,
  `release`, `stats`, and residency/error counters.
- `StreamTickReport`, `StreamStats`, `StreamError`.

## Verification

```sh
carrot fmt packages/asset_stream
carrot check packages/asset_stream
carrot lint packages/asset_stream --deny-warnings
carrot test packages/asset_stream
python scripts/unsafe_inventory.py
```

## Steady-state frame cost

Terminal entries remain queryable for residency/fallback but are no longer
visited in the frame-stage scans. A packed active list covers queued, reading,
decode and upload work; sorting still uses the original priority, dependency
rank and enqueue order. The graph-depth snapshot is refreshed only when the
membership/edges affecting it change (enqueue, release, cancellation or
corruption). Corrupt decode preserves the existing tick's ordering and
invalidates the next snapshot. An idle queue does not need its depth cache.
Warmed idle and singleton-pending frames allocate nothing; staging new data,
rebuilding an altered graph or growing the work buffers can allocate.
See [matched native scheduler measurements and limitations](bench/README.md).

## Read files and use them

```carrot
let mut disk = DiskSource.new(workers: 4)
disk.insert(7, "content/rock.mesh")
queue.enqueue(request).unwrap()      // asset_id 7, with the file's SHA-256
// Once a frame. `sink.deliver(7, kind, bytes)` makes the GPU or mixer resource.
let report = queue.tick_into(&mut disk, &mut sink, frame)
```

An asset larger than `max_upload_bytes_per_frame` waits for as many frames as
its size needs and then arrives whole. That frame is charged for all of it, so
no other large asset arrives beside it: the most that arrives in a frame is
about the budget or the largest asset, whichever is more. Give up a read with
`queue.cancel(id)` and then `disk.forget(id)`. When something far away comes
near, call `promote_priority`, or it keeps its old place in line.
`DiskSource.new(latency: …)` waits before every read, to try a game on a slow
disk.

The [crossing with content](../../spikes/world-services/README.md#crossing-with-content-from-disk)
uses all of this with real meshes, pictures, animation and sound.
