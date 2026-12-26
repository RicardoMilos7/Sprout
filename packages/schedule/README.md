# Sprout Schedule

Compile a frame schedule once, then reuse it. A phase is a group of systems that can compute independently. Explicit ordering and ECS read/write declarations determine its members; callback completion order never decides which results the world sees first.

## Build the plan

```carrot
use sprout_ecs.{Res, ResMut, access_for}
use sprout_schedule.Schedule

struct Wind {}
struct Light {}
struct ChangeWind { wind: ResMut<Wind> }
struct ChangeLight { light: ResMut<Light> }
struct Expose { wind: Res<Wind>, light: Res<Light> }

let mut s = Schedule.new()
let _ = s.add("wind", access_for<ChangeWind>()).unwrap()
let _ = s.add("light", access_for<ChangeLight>()).unwrap()
let _ = s.add("publish", access_for<Expose>()).unwrap()
let plan = s.compile().unwrap()
// Phase 0: wind and light. Phase 1: publish, after both writes.
```

Use `before("system", "dependent")` for explicit edges. Create named `set`s, add systems with `in_set`, and impose `before_sets` on whole groups. Systems may belong to several sets. Ordering through an empty set is still transitive, but an empty set does not cost a frame barrier. Conflicting writes follow explicit order first, then stable registration order. A bad access declaration is rejected when added. A cycle error gives an actual closed path of systems or set boundaries, not all the systems waiting behind it.

`Plan.systems_in(phase)` returns registration indices in deterministic publication order. Use `name`, `phase_of` and `conflicts` to explain why two systems are separated. `max_width()` is the batch capacity required. Compilation is a startup operation: the temporary graph uses one adjacency byte per pair of nodes (one per system, two per set), capped at 4,096 nodes. The reusable plan retains the phase indices, names and conflicts, not that matrix.

## Execute a frame

[The runnable example](examples/frame.ct) sets up **one** plan, executor and batch. On native a positive worker count builds a persistent pool. On browser or WASI, or with an explicit worker count of zero, the same source runs inline with identical phase semantics. Counts above 64 are errors, never silently clamped.

1. On the owner thread, `prepare(&state, system_id)` snapshots an **owned** work item for each system in the phase. The declaration must describe everything the system reads and writes.
2. A nonblocking `Fn(Input): Output` computes on owned values. Do not have a worker borrow the ECS world. Use value inputs (or thread-safe owned shared handles), and keep external effects out of workers if deterministic results matter.
3. After the barrier, the **owner** applies every output to `&mut state` in stable order. Systems in the next phase see these writes. A recoverable worker failure can be a `Result` payload; `apply` decides policy. A panic or permanently blocked callback is not recoverable cancellation.

Use `executor<Input, Output>(workers, compute)` once, reuse `Batch.new(plan.max_width())`, and call `execute_reusing` with prebuilt `FnMut` values for the hot loop. The returned `Dispatch` owns the batch for the next frame and counts phases, completed jobs, steals, and a worker bitmask. An undersized batch is returned to the caller **before** any preparation or world mutation. `execute`, `run_inline` and `run_parallel` are convenience forms. For an opaque function requiring the whole `&mut World`, use `plan.run_exclusive`: it runs on the owner thread. Declaring two opaque callbacks independent would not make two mutable world references sound.

## Reproduce the checks

From `packages/schedule`, with the engine's pinned Carrot toolchain:

```sh
carrot fmt --check . && carrot lint .
carrot test . --locked
carrot test . --release --locked
carrot run . --example frame
carrot run . --example frame --target wasm32-browser
# Native compilers with sanitizer runtimes:
carrot test . --sanitize thread
carrot test . --sanitize address,undefined
python3 tools/check_frame_allocations.py
```

On Linux x86-64, both the native demo (`workers=2`) and the real browser-target Wasm module executed by Node (`workers=0`) produced `phases=2 wind=11 light=13 visible=25`. This is not a GPU or physical-device claim. A timed rendezvous test requires **two distinct native workers simultaneously**; sequential callbacks cannot pass it. Another test compares 128 frames on real ECS worlds. The graph stress suite checks 96 seeded DAGs against an independent hazard oracle, and 32 further DAGs over three frames (1,152 published jobs) against immediate sequential execution. `tests/frame_cost.ct` separately measures setup plus one versus 1,000 two-system frames.

The local monolithic release allocation counters for the reused inline path were **16 requests / 529 bytes** at both 1 and 1,000 frames (setup included). This is zero additional Carrot heap requests for the 999 extra measured frames, not a claim about user callbacks or every native dispatcher. Native two-worker samples still allocate inside synchronization and are **not** zero-allocation: see [Carrot #2125](https://github.com/RicardoMilos7/carrot/issues/2125). Use the inline path for a strict allocation budget; use the pool when parallelism is worth its measured overhead. The check fails if counters are absent rather than treating null as zero ([Carrot #2126](https://github.com/RicardoMilos7/carrot/issues/2126)).

Where LeakSanitizer cannot inspect processes, `ASAN_OPTIONS=detect_leaks=0 carrot test . --sanitize address,undefined` separates address/UB evidence from leak detection. The tests forward that variable only when set; leave it unset on unrestricted CI to retain the leak scan.
