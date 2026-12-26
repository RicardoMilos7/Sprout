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
