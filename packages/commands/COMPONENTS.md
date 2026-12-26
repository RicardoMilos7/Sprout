# Edit a reflected component without a GUI

Use `ComponentDocument<T>` in an editor, CLI or protocol adapter to edit one entity’s **persisted** component properties. It uses `sprout_reflect`'s actual schema; there is no switch for each component type. Authority to edit the entity and publication back into ECS storage stay with the host. This API edits a document: it never overwrites a live component's transient cache by casting bytes.

```carrot
use sprout_commands.ComponentDocument
use sprout_core.WorldId
use sprout_reflect.{SchemaRegistry, component}

#[component("game.Health", 1)]
struct Health : Serialize, Deserialize {
    current: u8,
}

fn main() {
    let owner = WorldId.new(1, 23).unwrap()
    let mut schemas = SchemaRegistry.new()
    schemas.register<Health>().unwrap()

    let mut edit = ComponentDocument<Health>.new(owner, &schemas, &Health { current: 80 }).unwrap()
    let change = edit.replace("/current", "55").unwrap()
    assert_eq(change.before_json.as_str(), "80")
    assert_eq(edit.value().unwrap().current, 55)
    edit.undo(&change).unwrap()
    assert_eq(edit.read("/current").unwrap().as_str(), "80")
    edit.redo(&change).unwrap()
    assert_eq(edit.value().unwrap().current, 55)
}
```

* Paths are RFC 6901 JSON Pointers **relative to the component payload**. `/slots/0/item~1name` selects `item/name` in the first slot. A path must already exist and must use the current canonical wire name, not a load-time alias. `""` selects the whole payload; the record header is never editable.
* The replacement argument is **JSON text**, not display text: an integer is `"55"` as a Carrot string; a JSON string containing `fern` is `r#""fern""#`. Parsing uses Carrot's JSON parser with strict types and integers; numbers never travel through `f64` just to edit a neighboring property.
* Every operation either commits a fully typed, canonical record or changes nothing. Failure returns a structured `CommandError`, including `code`, `location`, `message` and `suggestion`. Unknown fields, invalid escapes or indices, stale undo, mismatched registered schemas, and writes to another owner all fail explicitly.
* A `PropertyChange` records the stable entity address, both component identifiers, the canonical path and exact before/after JSON. A host journal stores these small records rather than copying scenes. Undo requires the current field to equal the recorded new value; redo requires it to equal the old value. Independent changes elsewhere in the record do not conflict. This is a local conflict check, not a network authorization or revision protocol.
* Edits run **off the simulation/frame hot path**. Pointers are limited to 1,024 bytes / 16 levels; an old or new property is limited to 4,096 bytes and the complete component to 256 KiB. Snapshot encoding preserves exact integer tokens (including values above JavaScript’s 2⁵³ threshold). This API does not silently append missing array items or create unknown fields.

Run the fixture matrix with `carrot test packages/commands --lib --locked`. The library tests isolate generic property editing from separate native scene/CLI integration tests.
