# sprout_asset_io

Native-only adapter for [Sprout’s portable asset store](../assets/README.md).
Use `read_source(path)` for a bounded, blocking read during setup; use
`AssetLoader.submit`/`poll` for background work. `DiskCache` implements
`sprout_assets.AssetCache` using versioned, SHA-checked records and atomic
same-directory replacement. The portable core does not link threads, a
filesystem, or tempfile; browser hosts supply bytes instead.

See the [working examples and cache contract](../assets/README.md#cold-warm-and-background-imports).
`carrot test packages/asset_io --lib --locked` exercises real files, background
workers, rename, restart/reuse, malformed records and quiescent shutdown.

Use [sprout_asset_watch](../asset_watch/README.md) to automatically coalesce native file and sidecar changes and schedule bounded worker imports without frame I/O.
