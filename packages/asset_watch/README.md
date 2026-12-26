# sprout_asset_watch

Opt-in native asset reload via Carrot’s official `watch`: inotify on Linux,
kqueue on Apple platforms, ReadDirectoryChangesW on Windows or portable polling.
The core runtime still works without OS files. At setup, call
`AssetWatch.open(project_root)`, then `track("textures/paddle.png")`. Use that
returned absolute source path in your initial import. Paths are explicit
project-relative file names, not values an asset or OS notification can add.
The project's registered files, directories and symlink contents are trusted
configuration; this watcher is not a filesystem sandbox.

Each frame, publish finished imports with `loader.poll(&mut store)`, then call
`watch.pump_with(&store, &mut loader, cache, sprout_asset_import.read_source)`
for source PNG/WAV/GLB, or `pump` for pre-cooked assets. Unchanged frames
neither open files nor submit workers. This does not block waiting for a change.
At most 64 notifications are drained per call, duplicates coalesce, and a
lost-notification event invalidates the bounded list of registered assets, not
arbitrary new files. A bad or temporarily missing source leaves old bytes live;
after a transient worker error call `refresh_all()` or save again to retry.
An intentional rename is explicit: move source and sidecar, `untrack(old)`,
`track(new)` and `store.relocate(id,new_absolute_path)`. The UUID, not the
path or an untrusted rename event, remains authoritative. Call `close()` and
`loader.shutdown()` at teardown. Do not watch a shipping browser's filesystem.
