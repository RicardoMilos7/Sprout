# `sprout_script_abi`

Versioned C script ABI, field-named state serialization/migration, safe Carrot authoring facade, static shipping host, and transactional frame-boundary hot-reload coordinator for Sprout (M4, issues #35 and #36).

This is the low-level layer and has no scene or CLI support. To write game code,
use [`sprout_script`](../script/README.md).

## Modules

| Module | Purpose |
| --- | --- |
| `abi` | `ABI_VERSION`, `ABI_MAGIC`, plain `: C` layout records (`AbiStatus`, `AbiHeader`, `AbiFieldDesc`, `AbiScalarValue`, `AbiTickInput`, `AbiTickOutput`), symbol names, identifier validation, and `AbiError`. |
| `state` | Safe `FieldKind`, `FieldValue`, `FieldDef`, `ScriptSchema`, `StateSnapshot`, `MigrationReport`, and `migrate_state` / `migrate_state_with_report`. |
| `facade` | Safe `ScriptBehavior` authoring interface, `TickContext`, `LifecycleState`, and `StaticHost<T>` (zero `unsafe`, zero `std.dylib` dependency) for shipping and non-dylib targets. |
| `host` | `ScriptModule`, `BehaviorModule<T>`, `DynamicLibraryHandle` (gated to desktop targets), `TransactionalHost`, `ReloadHost`, and `ReloadOutcome`. |

## ABI v1 Contract

Only plain `: C` layout records, integers, floats, fixed byte arrays, and raw pointers to those records cross the dynamic-library boundary. No Carrot `String`, `List`, borrowed view, closure, or allocator object crosses the ABI.

Required C exports for ABI v1:

| Symbol | Signature | Rules |
| --- | --- | --- |
| `sprout_abi_version` | `() -> u32` | Must be probed first, before any other symbol. Must return `ABI_VERSION` (`1`). |
| `sprout_header` | `(*mut AbiHeader) -> AbiStatus` | Fills `AbiHeader` (`magic`, `abi_version`, `struct_size`, `field_count`, `flags`, `reserved`). Host rejects any mismatch. |
| `sprout_field_desc` | `(u32, *mut AbiFieldDesc) -> AbiStatus` | Describes serializable field `0..field_count`. Names are bounded ASCII identifiers (`[A-Za-z_][A-Za-z0-9_]*`, length `1..=64`), unique within the schema. |
| `sprout_read_field` | `(u32, *mut AbiScalarValue) -> AbiStatus` | Copies the current scalar value of field `slot` into caller-owned memory. |
| `sprout_write_field` | `(u32, *const AbiScalarValue) -> AbiStatus` | Validates kind and writes the scalar value into field `slot`. Must leave state unchanged on error. |
| `sprout_tick` | `(*const AbiTickInput, *mut AbiTickOutput) -> AbiStatus` | Runs one frame-boundary update on the host's main thread. |
| `sprout_on_unload` | `() -> AbiStatus` | Runs cleanup once before the dynamic library is unmapped. |

### Ownership and Lifetime Rules

- Every pointer passed into a script export is **caller-owned and borrowed only for the duration of that call**. Scripts must never retain pointers past return.
- No callback may escape the frame or register work that outlives `sprout_on_unload`.
- Once `teardown()` completes, the host marks the module torn down, unmaps any dynamic library handle, and rejects all subsequent `tick`, `read_state`, `apply_state`, `drain_pending`, and `teardown` calls without invoking any script callback.
- On Windows/macOS/Linux reload, each staged artifact **must** use a fresh path/tag different from the active artifact.

## Compatible vs. Incompatible ABI Changes

### Compatible (stay on `ABI_VERSION = 1`)

- Adding a new script state field with a valid default value (older snapshots receive the schema default).
- Removing a script state field (older snapshot values for that field are dropped cleanly).
- Reordering fields in a script schema (migration matches by field name, never slot index).
- Defining previously unused `reserved` flag bits in a backwards-compatible way where `0` preserves existing behavior.
- Adding an optional new C export symbol that older hosts ignore and newer hosts probe gracefully.

### Incompatible (requires bumping `ABI_VERSION`)

- Changing the layout, field order, field size, or alignment of any `: C` ABI record (`AbiHeader`, `AbiFieldDesc`, `AbiScalarValue`, `AbiStatus`, `AbiTickInput`, `AbiTickOutput`).
- Changing the signature, calling convention, error status semantics, or pointer ownership rules of any required export.
- Removing or renaming a required export symbol.
- Changing the numeric tag values of `ABI_KIND_*` or `ABI_STATUS_*`.
- Changing the type (`FieldKind`) of a retained state field in a script schema (rejected per-reload with `AbiError.TypeMismatch`, preserving the prior active module).

## Authoring Without `unsafe`

Game scripts implement `ScriptBehavior` in pure safe Carrot. In development builds on desktop, wrap modules in `TransactionalHost` / `ReloadHost`. In shipping builds and non-dylib targets (web, mobile), run the exact same `ScriptBehavior` inside `StaticHost<T>` with identical lifecycle and teardown guarantees.
