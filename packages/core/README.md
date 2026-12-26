# sprout_core

No engine or official package dependencies. The clock, handle allocator and
frame store are usable without a window, real time or a scheduler.

- **Simulation and display:** feed the same measured (or recorded) elapsed
  nanoseconds to `FixedClock.advance` and `VariableClock.advance`. Run each
  fixed tick with the **configured fixed duration**, not the variable delta.
  A fixed clock reports excess whole ticks and carries the sub-tick remainder.
  A variable clock clips elapsed time to its cap and reports the discarded
  nanoseconds. Both are deterministic and accept `u64.MAX` without wrap.
- **Runtime handles:** reserve a `SlotPool` at startup, `allocate()` an opaque
  handle, then `resolve(handle)` at use time. Wrong pool, released slot, stale
  generation, and out-of-range slot all yield `None`. Do not cache a raw slot
  index across a release. Release is O(1); capacity exhaustion returns `None`.
  Last-generation slots are retired rather than wrapped. The API owns IDs,
  not component memory.
- **Streaming and saves:** `WorldId.new(world_key, object_key)` identifies a
  durable object in a stable namespace; both numbers must be nonzero. The
  authoring/streaming layer assigns them and enforces uniqueness at import.
  Keep a WorldId→current RuntimeHandle map while a world is loaded. On unload
  release the handle; on reload keep the WorldId and allocate a fresh handle.
  Do not persist the process-local handle or mint IDs in a separate plugin.
- **Frame storage:** `FrameArena<T>.new(capacity)` reserves a bounded, typed
  contiguous store at startup. `push(value)` returns a `FrameKey`, or returns
  ownership of `value` in `Err` if full. Access through `get` and `get_mut`;
  borrowed values cannot be retained across a mutable reset. `reset()` drops
  every live item and reuses the allocation. Keys from another arena, an old
  frame or a retired epoch return `None`. Destructors of your own types may
  allocate; the storage operations themselves need no steady-state allocation.

```sh
carrot run packages/core --example fixed_clock
carrot test packages/core
carrot test packages/core --release
python3 scripts/frame_allocations.py
```

The allocation check runs two real, separate release-test processes with the
same capacity/reservations. It rejects missing counters and requires the one
that performs 10,000 allocate/resolve/release/push/read/reset cycles to use
exactly the same number of allocations and requested bytes as the setup-only
control.
