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
Saving a version-1 JSON snapshot stores world ID and entities sorted by ID,
not history. A loaded snapshot starts a fresh history.

`world` and object `id` are nonzero 64-bit identifiers written as exactly
16 lowercase hex digits. Use `Session.world_id(id)` to map the durable
pair to `sprout_core.WorldId`; never save an ECS slot or a JSON number that
would be rounded in JavaScript. Parents must exist in the same scene; cycles
are rejected. Delete leaf entities only, or reparent/delete the children first.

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
| undo / redo | empty object |

Inputs use strict JSON (duplicate and unknown fields rejected, bounded byte and
node limits, finite coordinates only). Version-1 authoring snapshots allow up
to 4,096 entities, 8 MiB parsed input, names of 1–96 UTF-8 bytes without control
characters, and up to 4 KiB per command JSON payload. These are authoring
bounds, not ECS runtime capacities.

The layer accepts no file paths, callbacks, scripts or OS handles, and does not
write anything outside its owned scene. Live ECS synchronization, a component
registry beyond the initial position record, prefab/asset/project persistence,
arbitrary command batching with atomic publication, editor and remote protocol
are later integration work; this package does not claim their functionality.

```sh
carrot fmt packages/commands --check
carrot check packages/commands --all-targets
carrot lint packages/commands --deny-warnings
carrot test packages/commands
carrot test packages/commands --release
```
