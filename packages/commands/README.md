# sprout_commands

A pure-Carrot edit-scene command layer used by tools, not by the per-frame
simulation. It depends only on core identity and the reflected schema package.

```carrot
use sprout_commands.{Session, Command, Entity, Position}

fn main() {
    let mut scene = Session.new("0000000000000001").unwrap()
    scene.execute(Command.Create(Entity {
        id: String.from("0000000000000002"),
        name: String.from("Player"),
        parent: .None,
        position: Position.origin(),
    })).unwrap()
    println(scene.snapshot().unwrap())
    scene.undo().unwrap()
    assert_eq(scene.count(), 0).unwrap()
    scene.redo().unwrap()
    assert_eq(scene.count(), 1).unwrap()
}
```

All successful edits have an inverse. Undo history is an in-memory stack of
specific changes, not whole-scene copies per edit. A new successful edit
invalidates redo; failed edits and malformed input leave both stacks intact.
Saving a version-2 JSON snapshot stores world ID, entities sorted by ID, and
registered component envelopes sorted by owner ID, not history. A loaded
snapshot starts a fresh history. Version-1 snapshots without components migrate
to version 2 automatically.

`world` and object `id` are nonzero 64-bit identifiers written as exactly
16 lowercase hex digits. Use `Session.world_id(id)` to map the durable
pair to `sprout_core.WorldId`; never save an ECS slot or a JSON number that
would be rounded in JavaScript. Parents must exist in the same scene; cycles
are rejected. Delete leaf entities only, or reparent/delete the children first.

A node says what an entity is besides its shape: a camera, a light, a sprite, a
timer. `NODE_KINDS` lists the kinds and `node_fields(kind)` their settings with
limits and defaults, so an editor can build its forms from them. Only settings
that differ from the default are stored. `NodeUse.number`, `whole`, `on` and
`text` read a setting with the default filled in.

`command_names()`, `command_schema(method)` and
`Session.dispatch(method, params_json)` define the transport-neutral edit API.
The schema comes from the actual typed records via `sprout_reflect`; fields,
types and declaration order aren't copied into a separate handwritten schema.
Errors have `code`, `location`, `message` and `suggestion` fields.

| Method | Parameters |
| --- | --- |
| create_entity | id, name, parent (ID or null), position {x,y,z} |
| delete_entity | id |
| rename_entity | id, name |
| reparent_entity | id, parent (ID or null) |
| set_position | id, position {x,y,z} |
| add_component | address {id,component,type_id}, value (registered Actor) |
| remove_component | address fields: id, component, type_id |
| set_visual | id, visual (null removes it) |
| set_game_component | id, name, settings [{name, value as text}] (null takes the component away) |
| set_resource | name, settings (null goes back to the defaults in the code) |
| set_system | name, on |
| set_node | id, node {kind, settings [{name, value as text}]} (null removes it) |
| set_property | address, path (RFC 6901), value_json (JSON text) |
| undo / redo | empty object |

Inputs use strict JSON (duplicate and unknown fields rejected, bounded byte and
node limits, finite coordinates only). Version-2 authoring snapshots allow up
to 300,000 entities, 128 MiB parsed input, names of 1–96 UTF-8 bytes without control
characters, and up to 4 KiB per command JSON payload. These are authoring
bounds, not ECS runtime capacities.

The layer accepts no file paths, callbacks, scripts or OS handles, and does not
write anything outside its owned scene. The [scene/ECS adapter](../scene)
materializes a completely validated snapshot into a new world and captures
its supported authoring projection; there is no incremental live synchronization
yet. Additional component codecs, prefab/asset persistence, editor and remote
protocol remain later integration work.


```sh
carrot fmt packages/commands --check
carrot check packages/commands --all-targets
carrot lint packages/commands --deny-warnings
carrot test packages/commands
carrot test packages/commands --release
carrot run games/commands-demo --locked
```

## Versioned components

`component_names()` and `builtin_schema(name)` discover registered concrete
types. The initial `sprout.Actor` type has u32 health, bool enabled, label and
a short list of tags. Only its concrete Carrot codec can enter a scene.
Registered components persist as normal JSON objects, e.g.:

```json
{
  "entity": "0000000000000002",
  "record": {
    "type_id": "<registered type ID>",
    "component": "sprout.Actor",
    "version": 2,
    "value": {"health": 100, "enabled": true, "label": "Fern", "tags": ["plant"]}
  }
}
```

The placeholder above is illustrative, not a valid ID. The schema name and
compact type ID must both match the registered concrete type. One Actor may
be attached to an entity. Deleting its owner requires removing the component
first (so deletion never silently loses persisted state). A version-1 Actor
with the old `hp` field migrates to the version-2 `health` field; conflicts,
unknown fields, future versions and mismatched identities are rejected.

Use `Session.read_component(&address, "/health")`, or dispatch an
`add_component`, `set_property`, or `remove_component` request. Edits use
the same `ComponentDocument<Actor>` validation and address-checked inverse
journal as the direct typed property API. Component properties cannot open
files, invoke functions, replace the envelope, or refer to another object.
The 96-byte actor label and eight 32-byte tags bounds are checked before
publication, including during loading and undo.

Stream persistence: `load_scene(&mut reader)` validates a full bounded scene,
and `save_scene(&scene, &mut writer)` performs a checked write and flush.
They accept caller-owned Carrot readers/writers only; neither opens a file.
For file replacement, publish a temporary file only after saving succeeds.


Native clients can submit `Session.execute_batch(commands)`: verification is
atomic and the group occupies one undo/redo step. `Session.entity_rows(first,
limit)` borrows only a visible window, clamping safely even at `usize.MAX`.
A remote transport may set a tighter page/response cap; that is separate from
the shared document bounds.
