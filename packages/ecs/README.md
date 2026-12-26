# sprout_ecs

A Sprout world assigns each live entity a generational, world-local
`RuntimeHandle`. Saves and streamed cells address an authored `WorldId` instead.
`detach` drops components and removes the live mapping. Spawning the saved ID
again produces a fresh handle; handles from a different world never resolve.

```carrot
use sprout_ecs.{World, WorldId, StorageKind}

struct Position : Copy { x: f32, y: f32 }
struct Selected {}

fn main() {
    let mut world = World.new(7, 1000).unwrap()
    let _ = world.register<Selected>(StorageKind.Sparse)
    let id = WorldId.new(7, 42).unwrap()
    let e = world.spawn(id).unwrap()
    let _ = world.add(e, Position {x: 4.0, y: 1.0})
    let _ = world.add(e, Selected {})
    let _ = world.inspect<Position,_>(e, |p: &Position| println("{}", p.x))
    let _ = world.detach(e)
}
```

All components default to dense: each occupied component signature has an
archetype and each component has its own contiguous typed column for that
archetype. Insertion/removal transfers retained values, never clones them;
swap-removal is allowed to change row order. No row or column pointer is
public. Sparse components maintain dense values with a slot index and full
generation check. Toggling them does not create archetypes.

A world uses the compiler's **exact runtime type** test, not a string or a
hash, to retrieve the column for a component. The only erased boxes live in a
private registry. The type check and scope for a raw projection guard every
projection. The callback sees only its checked borrow, not the box or pointer.
Adding a duplicate is rejected without replacing the existing component; the
provided owned argument is dropped. A rejected stale handle cannot destroy or
read a value in a reused slot. Source row order, registry indices and runtime
type identity are not storage formats. Archetypes persist when empty and are
reused on later transitions.

```sh
carrot test packages/ecs
carrot test packages/ecs --release
```

## Systems and resources

A system such as `fn integrate(pos: &mut Position, vel: &Velocity)` runs with
`world.each_write_read<Position,Velocity,_>(integrate)`. Entities missing either
component are skipped. The call rejects an aliased mutable/read pair before
visiting a row. The same code joins dense/dense, sparse/dense, dense/sparse,
or sparse/sparse storage. `set_resource<T>`, `read_resource<T>` and
`write_resource<T>` operate on a separate singleton namespace.

At registration time, `access_for<MyParams>()` reflects a named struct of
`Read<T>`, `Write<T>`, `Res<T>`, `ResMut<T>`, `EventRead<T>`, `EventWrite<T>`
and `Commands`. Inspect `valid()` before admitting a system; an invalid set
conflicts even with the empty set. Unknown structural commands conservatively
conflict with every declared access. This describes what can run together; it
does not by itself execute work in parallel.

Carrot's safe `any` downcast currently consumes the box. Until
[carrot#2121](https://github.com/RicardoMilos7/carrot/issues/2121) adds
borrowed downcasts, Sprout's private registry validates the *exact*
monomorphized Store type before using its stable address. No user component
is cast by its name, size, layout, or a hash.

For the game loop, bind a system **once** and use the registered instance:

```carrot
let mut motion = WriteRead<Position, Velocity>.bind(integrate)
let accesses = motion.accesses()                // register before frame loop
let updated = motion.run(&mut world).unwrap()   // zero allocations per frame
let selected = motion.run_filtered<Selected>(&mut world, Filter.With).unwrap()
```

Carrot boxes a named function when it becomes an owned callable. Rebuilding
it on each call costs a heap allocation even for a noncapturing function;
`bind` retains that callable. `Filter.With` and `Filter.Without` test genuine
membership for sparse and dense types; an unregistered component never
matches a positive filter. A filtered query does not weaken the scheduler's
write conflict. Unknown reflected parameter types fail closed rather than
invoking a user function that merely has the right name.

`CARROT_BIN=carrot python3 packages/ecs/qa/check_diagnostics.py` compiles
two intentionally invalid client programs: mutating a declared shared input
must produce E0141 and changing a world during an active query must produce
E0110. The independent random reference model covers 7,200 deterministic
operations including entity reuse, component toggles, migration and movement.
Separate tests count destructors of owned and zero-sized values.

[Benchmark method, raw results and reproduction](bench/README.md).

## Frame changes, commands and hierarchy

A query never permits structural mutation through its live component borrows.
Queue inserts, replacements, removals, parenting or subtree destruction in a
`CommandBuffer`; call `apply(&mut world)` **after** iteration. Application
is FIFO, returns accepted/rejected counts, drops rejected owned payloads and
continues past stale targets. Target `EntityTarget.Handle(h)` for that exact
generation, or `EntityTarget.Stable(id)` to resolve the current incarnation
at the barrier. A queued spawn and later inserts using its stable ID therefore
compose deterministically.

Call `watch_structure(true)` to observe spawn/despawn/reparent, and
`watch_component<T>()` for component add/replace/remove and potential mutation
through a write query. Tracking is opt-in. Existing unchanged components do
not acquire fake change history when observed. `changed_at<T>(handle)` is
generation-qualified, returns None after removal, and tracks only the written
side of a query. An exclusive visit counts even when the user's callback
retains the old value. `reserve_changes(n)` warms both buffers. Ordinary
unobserved systems pay no allocation for notification.

`publish_frame()` swaps in a read-only ordered batch, advances the wrapping
u64 tick, and retains buffer capacity. `ChangeTick.after` uses half-range
serial ordering; do not treat snapshots older than half the range as ordered.
`Observers.dispatch` visits **that snapshot** in event order, then observer
registration order. Calling it again explicitly replays the snapshot. Handlers
receive commands, not the world, so their edits are published on the **next**
boundary and cannot recursively invalidate the current event. For arbitrary
typed messages, `Events<T>` has the same ordered send/next-publish behavior.

`reparent(child, Some(parent))` appends to the sibling order; setting the
same parent is a no-op, `None` detaches the subtree without deleting it.
Stale/cross-world handles and cycles are rejected before changing anything.
`detach(root)` walks children in insertion order, destroying descendants
before their parent without recursion. Each destroyed entity's tracked
component removals are published in registration order before its despawn.
Only entities with relationships occupy the link map; ordinary isolated
entities keep the small hot row metadata.

Run the whole example:

```sh
carrot run packages/ecs --example frame_barrier
```

### Start a positive query from a rare tag

For a sparse tag held by only a few entities, avoid scanning the whole world:

```carrot
let mut motion = WriteRead<Position, Velocity>.bind(integrate)
let access = motion.filtered_accesses<Selected>() // register once
let n = motion.run_from<Selected>(&mut world).unwrap()
```

This visits precisely the intersection of `Position`, `Velocity` and `Selected`,
including when the filter is one of the inputs. A sparse selector walks its
packed entries; a dense selector falls back to the ordinary `With` traversal,
and an unregistered selector matches nothing. The update and change-event order
is the selector's packed order (removals can swap entries). Use `run_filtered`
when you require the usual archetype/row order or a negative filter. Both paths
use the same conflict declarations; neither permits structural mutation in the
callback.

At high occupancy packed sparse traversal may cost more than the ordinary
contiguous loop. The ordinary filter checks a completely full/empty sparse
set once and can skip redundant membership tests. See [measurements for three
selection densities and their tradeoff](bench/README.md#sparse-selections).
