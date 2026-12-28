# Coming from Bevy, Godot or Unity

Follow one object through the [Crate Room tutorial](crate-room.md) to see where to make a change. **Walker** is the scene object; **Walker.speed** is a number on one of its components; **steer** is a function that runs for every matching character. Changing one of these has a different scope than changing another.

## If you know Bevy

- Put a struct marked `#[component]` on an entity. Mark shared state such as the win condition with `#[resource]`. A `Query<(&mut CharacterController, &mut Transform, &mut Walker)>` visits only objects with all three components. Do not copy the query’s borrowed values into long-lived state.
- Startup setup is a `#[system(Phase.Startup)]` function. For an explicit dependency look for `#[system, after("weigh")]` on the door-opening function in [room.ct](../../games/room-demo/src/room.ct). Sprout generates registration from your annotated source; you need not edit generated `src/lib.ct`.
- Model the room’s escape condition as a resource, not a component you must find by name. A command in a system is deferred; test downstream effects at a stage boundary rather than assuming a spawned entity exists halfway through the same query.

## If you know Godot

- Use the **Scene** tree and **Inspector** to place a **Walker** and configure its per-instance speed. The tree describes hierarchy and transforms, not the order of every update.
- Instead of attaching a script per node with a processing callback, put the data in a component and match it in a system. One copy of `steer` serves every instance with the right components.
- For an entry signal, read a typed event. Cliff Hop’s [collect](../../games/hop-demo/src/hop.ct) reads `Entered` events, changes a score and asks for the coin to be removed. Moving a collider or changing an event reader is a different edit from reparenting a scene object.

## If you know Unity

- Think of the Inspector’s component fields as serialized per-object settings. Adding a custom component struct gives the Inspector data to edit; editing its default does not overwrite values already saved in a scene.
- Rather than an `Update()` for each behaviour, write one system whose input types state what it reads and writes. Keep one room-wide value in `Res<Room>` or `ResMut<Room>`; do not store a global reference to an arbitrary object to find it.
- Treat a sensor as physics data. In Crate Room the plate counts `ContactStarted` and `ContactEnded`; the door system reads that count and sets a velocity. It is not a viewport animation that only runs in the editor.

Try changing the player’s speed, then run a rule test, a real scene play-through, and a packaged build. [The test guide](gameplay.md#test-at-the-right-level) explains what each check does and does not prove.
