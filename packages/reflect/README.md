# sprout_reflect

One annotated Carrot declaration describes a component to the inspector, scene files and command layer. The engine does not look up a type by its source filename, memory layout or address. This package has **no editor, ECS or platform dependency**.

## Start with a component

```carrot
use std.serialize.{alias, default}
use sprout_reflect.{Component, ComponentCodec, component}

struct Vec2 : Serialize, Deserialize {
    x: f64,
    y: f64,
}

#[component("game.Motion", 2)]
struct Motion : Component, Serialize, Deserialize {
    /// World-space translation in metres.
    #[alias("translation")] position: Vec2,
    #[default] hidden: bool,
}
```

Choose the qualified name deliberately. Renaming the Carrot struct or changing its module need not change its persistent identity. Changing `game.Motion` **does** change it. Versions start at 1. Add a field with a default or an old spelling as an alias when you need old files to remain readable. Changing a field's meaning requires an explicit application-level migration, not merely a higher version number.

Run the [complete example](../../games/reflect-demo/src/main.ct) from the repository root:

```sh
carrot run games/reflect-demo --locked
carrot test packages/reflect
carrot test packages/reflect --release
carrot test packages/reflect --target wasm32-browser  # Node, not browser UI
```

The demo is a workspace package so it uses the real root lockfile even with official dependencies ([Carrot #2123](https://github.com/RicardoMilos7/carrot/issues/2123)). It prints the field documentation, writes this version-2 scene record, then reads a genuine version-1 shape and reports `/value/translation -> /value/position`:

```json
{"type_id":"dcc931f88cc8abe9","component":"game.Motion","version":2,"value":{"position":{"x":1.25,"y":-3},"hidden":false}}
```

## Use the same schema three ways

| Consumer | API | What it gets |
|---|---|---|
| Inspector | `codec.schema().shape.field("position")` | The canonical field, source name, wire name, aliases, doc comment, default/optional flag and recursively typed shape. Unit-enum choices carry their actual wire spellings. |
| Scene or hot-reload snapshot | `ComponentCodec<Motion>.new()?`, then `codec.encode(&motion)?` and `codec.decode(text)?` | The codec derives the descriptor once. Decoding returns the typed value, source version and old/new RFC 6901 paths for migrated fields, including nested arrays. |
| Command discovery | `registry.register<Motion>()?`, `registry.find(name, id)`, then `schema.schema_json()?` | Metadata by **both** stable FNV-1a/64 ID (16 hexadecimal digits, lossless in JavaScript) and full logical name. Duplicate registrations and hash collisions are errors. A match does not grant access to ECS storage. |

Create the registry with `let mut registry = SchemaRegistry.new()` from `sprout_reflect`. The ID is an index, not an authentication scheme. `component_schema<T>()` or `value.reflect_schema()` builds owned metadata; `encode_component` and `decode_component` are one-shot helpers for small tools. Prefer a cached codec for a batch. Field and enum declarations are emitted in source order; identical supported declarations and values yield repeatable JSON. Reordering source fields may reorder the output, not the component identity.

## What loads, and what fails

* Integers, finite JSON numbers, booleans, strings/chars, unit, plain nested records, `Option<T>`, `List<T>` and unit-only enums are supported. Standard `#[rename]`, `#[alias]`, `#[default]` and symmetric `#[skip]` on fields are read directly from the declaration. New encoding always uses canonical names. `Option` can be absent or null.
* A misspelled field, duplicate key, alias and canonical spelling of the same field, unknown enum choice, mismatched type ID/name, missing required field, fractional/out-of-range integer, unsupported schema version or wrong JSON type fails the load. Unknown fields are **not** silently dropped. Paths use JSON Pointer escaping, so a literal `/` or `~` in a field name is unambiguous.
* Untrusted component records are capped at 256 KiB, 32 JSON levels and 8,192 JSON nodes. Reflected types are limited to 16 nested edges. The package does not encode process-local references, function pointers, maps, custom serde wire adapters or payload enums. These require explicit persisted records; a guessed layout is worse than a rejected schema.
* Fixed-size array **metadata** includes the real element type and extent. Native standard `Serialize`/`Deserialize` derives for `[T; N]` are not yet available ([Carrot #2122](https://github.com/RicardoMilos7/carrot/issues/2122)); prefer a named record with the exact fields or a validated list until then. No fixed-array wire format is silently substituted.
* This is the component record/descriptor layer. It does not construct an editor, migrate arbitrary application logic, persist raw ECS entity handles or dispatch dynamic property writes. The receiving subsystem retains its typed storage and permission checks.

**Browser floating-point boundary.** The portable example intentionally persists coordinates as `f64` on all targets. On the pinned Carrot revision, `f32.parse` and therefore JSON-to-`f32` cannot link on `wasm32-browser` (missing `strtof`). The [minimal probe](probes/browser_f32_parse.ct) passes natively and reproduces the upstream [Carrot #2124](https://github.com/RicardoMilos7/carrot/issues/2124) failure under Wasm; this is not a workaround in the compiler or a claim that `f32` browser deserialization works.
