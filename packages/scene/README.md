# sprout_scene

The off-frame authoring scene/ECS adapter. No renderer, editor, input, file
paths or OS dependencies. It converts the registered, validated Sprout
authoring scene to a fresh `sprout_ecs.World`, with real typed `SceneName`,
`Position` and optional `Actor` components and runtime hierarchy links.

- `materialize(&scene, capacity)`: validates capacity, spawns all authored
  identities, attaches typed components and resolves parents in a second
  pass. A child ID can sort before its parent's ID. Failures never mutate an
  existing world; the new world is returned only after completion.
- `load_world(&mut reader, capacity)`: reads/validates the entire bounded
  scene, including version-1 migration, before materializing anything.
- `instance.world()` / `instance.world_mut()`: inspect or run actual ECS
  code against the instance. Stable IDs are resolved explicitly:
  `world.find(WorldId.new(world_key, object_key).unwrap())`.
- `instance.snapshot()`: capture the supported authoring projection of
  **current** runtime data, including new/deleted entities, parent changes and
  changed typed values. Output is canonical version-2 scene JSON, ordered by
  durable identity. Missing required name/position or invalid Actor data
  rejects the capture, without mutating ECS.

Snapshots persist the world and object IDs, never a runtime handle or
allocator slot. Loading or unloading/reloading an entity allocates a fresh
handle. An old handle does not validate in a newly materialized world. The
ordered projection of names, positions, parents and registered Actors
round-trips byte-for-byte; transient simulation components, arbitrary user
types and resources are intentionally not included. This is not a generic
runtime save-state format, nor yet the optimized shipping asset format.

For persistence, `sprout_commands.load_scene` and
`sprout_commands.save_scene` take caller-owned readers/writers and propagate
short write/read/flush errors. They open no paths. The caller must use a
temporary output and publish successful writes atomically if replacing a file.

```sh
carrot fmt packages/scene --check
carrot check packages/scene --all-targets --locked
carrot lint packages/scene --deny-warnings
carrot test packages/scene --locked
carrot test packages/scene --locked --release
carrot run games/scene-demo --locked
# Fern health: 75; stable ID retained: true; new handle: true
```

The example edits a real ECS component, captures a snapshot, loads a fresh
world and checks the value and durable identity. Tests cover live changes,
parent resolution, versioned authoring load, insufficient capacity, invalid
component projection and old-handle rejection.
