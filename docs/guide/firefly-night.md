# Firefly Night: components, systems, events and order

**Goal:** write a small game from nothing, one file at a time, and know what each part is for. It takes components, systems, a resource, an event, an order, a game state and a test. Complete [tool setup](README.md#install-the-tools) first. You do not need Studio or physics for this page.

Every file below is complete. A check of Sprout copies them out of this page, builds the game and compares what it says, on Windows, Linux and macOS.

```sh
sprout game new firefly --starter empty --engine "/path/to/Sprout"
```

## 1. A component and a system

Replace `src/game.ct` with this:

```carrot src/game.ct
//! Someone who walks around with a jar.
priv use sprout_game.{Commands, Input, Look, Phase, Query, Res, Time, Transform, Vec3, component, system}

/// Walks with the controls and catches what is near.
#[component]
struct Catcher {
    /// Units a second.
    speed: f32,
    reach: f32,
}
Catcher : Default {
    fn default(): Catcher {
        Catcher { speed: 4.0, reach: 0.8 }
    }
}

#[system(Phase.Startup)]
fn arrive(commands: Commands) {
    let _ = commands.spawn("Catcher").at(Vec3.zero()).with(Look.new("cube", 0x8a5a3a)).with(Catcher.default())
}

#[system]
fn walk(catchers: Query<(&mut Transform, &Catcher)>, input: Res<Input>, time: Res<Time>) {
    for (at, catcher) in catchers.iter() {
        at.position = at.position + input.value.stick().scaled(catcher.speed * time.value.delta)
    }
}
```

- `Catcher` is a **component**: data that an object can have. It does nothing by itself. `Default` says which values a new one gets in Studio.
- `walk` is a **system**: a function that runs every frame. Its parameters say what it needs, and Sprout passes them. `Query<(&mut Transform, &Catcher)>` finds every object that has both, to change the first and read the second. With two catchers, both walk.
- `arrive` runs once, in `Phase.Startup`. Sprout calls it because of its mark: there is no list of systems to keep. In a larger game you place the first objects in Studio, and their components are the same.
- `Commands` make and remove objects. That happens when the system has returned, so nothing changes under a query that is still being read.
- `time.value.delta` is the length of the frame. Multiply speeds by it, and the game is as fast on every computer.

Hold the stick to the right for a second:

```sh
sprout game run firefly --stick 1,0 --frames 60 --json
```

The last line lists every object. The catcher has walked four units, as its speed says:

```text
"name":"Catcher","mesh":"cube"
"position":{"x":3.99
```

## 2. An event, a resource and an order

Add `src/fireflies.ct`:

```carrot src/fireflies.ct
//! Fireflies, and what happens when one is caught.
priv use sprout_game.{
    Commands,
    Entity,
    EventReader,
    EventWriter,
    Log,
    Look,
    Phase,
    Query,
    Res,
    ResMut,
    Time,
    Transform,
    Vec3,
    after,
    component,
    event,
    resource,
    system,
}

priv use game.Catcher

/// Bobs up and down around the height it started at.
#[component]
struct Firefly {
    height: f32,
    /// Seconds from one high point to the next.
    beat: f32,
}
Firefly : Default {
    fn default(): Firefly {
        Firefly { height: 0.5, beat: 2.0 }
    }
}

/// A firefly went into the jar.
#[event]
struct Caught {
    firefly: Entity,
}

#[resource]
struct Jar {
    fireflies: u32,
}

#[system(Phase.Startup)]
fn hatch(commands: Commands) {
    for i in 1..=3 {
        let at = Vec3.new(2.0 * i as f32, 0.5)
        let _ = commands.spawn("Firefly").at(at).with(Look.new("sphere", 0xffe066)).with(Firefly.default())
    }
}

#[system]
fn bob(fireflies: Query<(&mut Transform, &Firefly)>, time: Res<Time>) {
    for (at, firefly) in fireflies.iter() {
        let turn = time.value.elapsed as f32 / firefly.beat * 6.283
        at.position.y = firefly.height + 0.2 * turn.sin()
    }
}

#[system, after("walk")]
fn catch(
    catchers: Query<(&Transform, &Catcher)>,
    fireflies: Query<(Entity, &Transform, &Firefly)>,
    caught: EventWriter<Caught>,
) {
    for (from, catcher) in catchers.iter() {
        for (firefly, at, _) in fireflies.iter() {
            if at.position.distance(from.position) < catcher.reach {
                caught.send(Caught { firefly })
            }
        }
    }
}

#[system, after("catch")]
fn keep(caught: EventReader<Caught>, jar: ResMut<Jar>, commands: Commands, log: Log) {
    let mut jar = jar
    for one in caught.read() {
        commands.despawn(one.firefly)
        jar.write().fireflies += 1
        log.info("The jar holds {jar.read().fireflies}")
    }
}
```

- `Caught` is an **event**: something that happened. `catch` only decides that a firefly was caught. `keep` decides what follows. A sound or a shower of sparks can be a third system that also reads `Caught`, without a change to these two.
- `Jar` is a **resource**: there is one for the whole game, not one on every object. Ask for `Res<Jar>` to read it and `ResMut<Jar>` to change it.
- `after("walk")` is the **order**: catch where the catcher is now, not where it was a frame ago. Without it, systems of a phase run in the order of their files and lines, and here `fireflies.ct` would come before `game.ct`. Write down every order that matters, and moving a function never changes the game.

```sh
sprout game run firefly --stick 1,0 --frames 120 --json
```

```text
"frame":24,"system":"keep","text":"The jar holds 1"
"frame":52,"system":"keep","text":"The jar holds 2"
"frame":80,"system":"keep","text":"The jar holds 3"
"name":"Jar.fireflies","value":3
```

You get the same frame numbers. A run depends only on the code, the input and the seed, which is why a test can check it.

## 3. A state of the game

Add `src/night.ct`:

```carrot src/night.ct
//! The night begins, and ends when every firefly is in the jar.
priv use sprout_game.{Commands, Look, Query, Res, State, Vec3, on_enter, state, system, while_in}

priv use fireflies.{Firefly, Jar}

#[state]
enum Night {
    Catching,
    Over,
}

#[system, while_in("Night.Catching")]
fn finish(jar: Res<Jar>, left: Query<&Firefly>, night: State<Night>) {
    if left.is_empty() && jar.value.fireflies > 0 {
        night.request(Night.Over)
    }
}

#[system, on_enter("Night.Over")]
fn moonrise(commands: Commands) {
    let _ = commands.spawn("Moon").at(Vec3.new(0.0, 4.0)).with(Look.new("sphere", 0xf4f1de)).during(Night.Over)
}
```

A **state** is an enum, and its first value is where the game starts. `while_in` runs a system only in one state, so `finish` needs no `if` for it. `on_enter` runs once at the change. What is spawned with `.during(Night.Over)` goes away when that state ends: a restart would only have to request `Night.Catching` and hatch new fireflies.

```sh
sprout game run firefly --stick 1,0 --frames 120 --json
```

```text
"name":"Moon","mesh":"sphere"
```

## 4. A test

Add `src/game_tests.ct`:

```carrot src/game_tests.ct
//! Plays the game without a window.
priv use sprout_game.{Controls, Setup, Stage}

priv use lib.app

test "walking right fills the jar and ends the night" {
    let mut stage = Stage.new(app(), List.new(), Setup.new()).unwrap()
    for _ in 0..30 {
        let _ = stage.tick(1.0 / 60.0, Controls.axes(1.0, 0.0)).unwrap()
    }
    let early = stage.view()
    assert_eq(early.bodies.len(), 3)?
    for _ in 0..90 {
        let _ = stage.tick(1.0 / 60.0, Controls.axes(1.0, 0.0)).unwrap()
    }
    let names = stage.view().bodies.iter().map(|b| b.name.clone()).collect<List<String>>()
    assert_eq(names, ["Catcher".to_string(), "Moon".to_string()].to_list())?
}
```

A `Stage` is the whole game without a window. `app()` is all that you have marked. The test holds the stick to the right, counts who is there after half a second, and then who is left at the end.

```sh
carrot test firefly
```

```text
1 passed, 0 failed
```

## 5. Change it while it runs

```sh
sprout game run firefly --watch --stick 1,0
```

Change `speed: 4.0` to `1.0` in `src/game.ct` and save it. After a second or two the catcher slows down where it is, and the jar keeps what is in it: new code gets the data of the running game. A field that still has its old default takes the new one, and a field that the game has changed keeps its value. A mistake in the code does not stop the game either. You read what is wrong, and the old code goes on until you save a version that compiles. End it with Ctrl+C.

Some things to try, from small to large:

1. Give one firefly another `beat` in `hatch`.
2. Add a component `Shy { distance: f32 }` and a system that moves shy fireflies away from the catcher. Should it run before or after `catch`?
3. Send the player back to `Night.Catching` when they press `use`, with new fireflies and an empty jar. Extend the test first.

If the compiler does not know `after` or `while_in`, add it to the `priv use sprout_game` line: the marks are imported like everything else.

## Where to go on

| You want to | Read |
| --- | --- |
| Look up what a system can ask for | [Game API with examples](../../packages/game/README.md#what-a-system-can-ask-for) |
| Give objects what always belongs together | [Required components and bundles](../../packages/game/README.md#components-that-belong-together) |
| Run systems in groups or under a condition | [Groups and conditions](../../packages/game/README.md#groups-and-run-conditions) |
| React only to what changed | [Added, changed and removed](../../packages/game/README.md#react-only-to-work-that-changed) |
| Save the jar | [Player saves](../../packages/game/README.md#player-saves-are-not-reload-snapshots) |
| Place objects, tiles and pictures by hand | [Cliff Hop](cliff-hop.md) (2D) or [Crate Room](crate-room.md) (3D) |

[Guide home](README.md) · [Read a Sprout game](gameplay.md) · [Coming from Bevy, Godot or Unity](other-engines.md)
