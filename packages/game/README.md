# `sprout_game`

Write a game as an entity component system. Mark structs and functions in ordinary
Carrot files; Sprout finds them, writes the code that joins them and runs it.

```carrot
priv use sprout_game.{Input, Query, Res, Time, Transform, component, system}

/// Moves with the controls.
#[component]
struct Player {
    /// Units a second.
    speed: f32,
}
Player : Default {
    fn default(): Player {
        Player { speed: 4.0 }
    }
}

#[system]
fn walk(players: Query<(&mut Transform, &Player)>, input: Res<Input>, time: Res<Time>) {
    for (at, player) in players.iter() {
        at.position = at.position + input.value.stick().scaled(player.speed * time.value.delta)
    }
}
```

Nothing has to be registered. Give `Player` to an object in [Studio](../../editor/README.md#make-a-game),
or start with `sprout game new NAME --engine ROOT` and the [CLI](../../cli/README.md#write-and-run-a-game).

| Idea | How to write it |
| --- | --- |
| Entity | An object of the scene, or `commands.spawn("Name")`. `Entity` is its identity |
| Component | `#[component] struct`: data an entity can have |
| System | `#[system] fn`: runs every frame over what its parameters ask for |
| Resource | `#[resource] struct`: one value for the whole game |
| Event | `#[event] struct`: something that happened, for any system to hear |

Every component, resource and event needs a default for its fields. Numbers, `bool`,
`String`, `Vec3`, `Entity`, enums without data, structs of the game's own, and `Option`
and `List` of all these to any depth can be edited in Studio. A struct inside a field
says `Clone, Serialize, Deserialize`.

### How Studio edits a field

`#[edit(…)]` above a field says how the Inspector shows it. The game itself does not
look at it: code can still put any value there.

```carrot
struct Stop : Clone, Serialize, Deserialize {
    at: Vec3,
    #[edit(min: 0.0, step: 0.5, unit: "s")]
    wait: f32,
    #[edit(pick: Pick.Color)]
    glow: u32,
}
#[component]
struct Tour {
    stops: List<Stop>,
    #[edit(min: 0.0, max: 12.0, step: 0.5, unit: "m/s", group: "Flight")]
    speed: f32,
    #[edit(pick: Pick.Sound)]
    hum: String,
    #[edit(hidden: true)]
    next: u32,
}
```

| Setting | What it does |
| --- | --- |
| `min`, `max` | A number typed beyond them becomes the limit |
| `step` | Adds − and + beside the number |
| `unit` | Is written after the field |
| `group` | Puts fields with the same group under one heading that folds |
| `hidden` | Leaves the field out of the Inspector and the World panel |
| `pick` | `Pick.Color` for a number; `Pick.Picture`, `Pick.Model`, `Pick.Sound`, `Pick.Scene` or `Pick.Prefab` for a `String` or a list of them: a list to choose from, and a place to drop one |

Import `edit`, and `Pick` where it is used, from `sprout_game`. A setting that Studio
cannot read is listed with its line in the **World** panel.

`value_at`, `items_of` and `change_at` read and change a part of a stored value by its
path, such as `stops/2/wait`. `Poke` takes the same paths as its field; there
`stops/+2` puts a value before item 2, `stops/-2` removes it and `stops/2>0` moves it.

## What a system can ask for

An annotated system takes as many of these as it needs, in any order. The compiler checks the concrete types; access conflicts are rejected before the game starts.

| Parameter | What it gives |
| --- | --- |
| `Query<(&mut A, &B)>` | Every entity that has both, to change `A` and read `B`. Up to eight parts; a part can be a tuple of its own |
| `Query<(Entity, &A, Option<&B>)>` | Also who it is, and `B` if there is one |
| `Query<&A, With<B>>`, `Query<&A, (With<B>, Without<C>)>` | Only entities with or without other components |
| `Query<&A, Or<(With<B>, With<C>)>>` | Entities that pass at least one of the filters |
| `Index<A>` | `of(&value)` the entities whose `A` has that value, and their `count(&value)` |
| `Res<T>`, `ResMut<T>` | Read with `Res.value`; with `ResMut`, use `read()` or `write()` on a mutable binding. |
| `EventReader<T>`, `EventWriter<T>` | `read()` the events since the last run; `send(event)` |
| `Commands` | Make and remove entities and components |
| `Transforms` | Read a current `local(entity)` or `world(entity)` pose, including edits by earlier systems |
| `Family` | `parent(entity)` and `children(entity)` |
| `PhysicsQueries` | `cast(…)` a ray or a ball through the [physics world](#physics) |
| `Log` | `info` and `warn` lines for the console |

`query.iter()` goes through the matches, `get(entity)` looks one up, and `count()`,
`is_empty()` and `has(entity)` do what they say. There is also:

| Call | What it gives |
| --- | --- |
| `single()` | The only match, or an error: `NotSingle.None`, or `NotSingle.Several(n)` |
| `get_all(entities)` | Several matches at once, in the order asked for. The error names the entity that is missing or was asked for twice |
| `sorted(key)` | All matches, the smallest key first, such as `\|a: &(Entity, &Card)\|: i32 { a.1.layer }` |
| `sorted_by(compare)` | All matches in the order `compare` gives, for keys such as `f32` with `total_cmp` |
| `pairs(act)` | Calls `act(one, other)` once for every two different entities. Both can be changed |

```carrot
#[system]
fn collide(balls: Query<(&mut Ball, &Transform)>) {
    balls.pairs(|one: (&mut Ball, &Transform), other: (&mut Ball, &Transform)| {
        if one.1.position.distance(other.1.position) < 1.0 {
            one.0.hits += 1
            other.0.hits += 1
        }
    })
}

#[system]
fn cheer(teams: Index<Team>, goals: EventReader<Goal>, log: Log) {
    for goal in goals.read() {
        log.info(format("{} players cheer", teams.count(&Team { side: goal.side })).as_str())
    }
}
```

The engine keeps an `Index` up to date. It compares all fields of the component and
holds what every entity had when the system began, so it finds an entity under its
new value from the next system on. `pairs` does what two nested loops would: a
thousand entities make half a million pairs.

Two queries of one system may not change the same component of the same entity: tell
them apart with `Without<…>`. Sprout refuses the system otherwise and says why.

```carrot
#[system]
fn shoot(players: Query<&Transform, With<Player>>, input: Res<Input>, commands: Commands) {
    for at in players.iter() {
        if input.value.pressed("use") {
            let _ = commands
                .spawn("Shot")
                .at(at.position)
                .with(Look.new("sphere", 0xffcc33))
                .with(Shot { speed: 12.0 })
        }
    }
}
```

`commands.entity(e).with(x)` adds or replaces a component, `.without<T>()` removes it,
`.under(parent)` moves the entity and `commands.despawn(e)` removes it with everything
below it. What a system asks for is done before the next system runs.

## Components that belong together

A component can say what it cannot do without:

```carrot
#[component, requires(Health, Armor)]
struct Player {
    speed: f32,
}
```

An entity that gets a `Player`, from a scene or from code, also gets a `Health` and an
`Armor` with their defaults, unless it has them. What those require comes along too. Only
getting the component does this: if a system takes `Health` away, it stays away. Studio
adds them with their owner, says why they are there and asks before it removes one. A
circle of requirements is reported before the build.

A bundle is a struct of components that are given in one call:

```carrot
#[bundle]
struct Shot {
    at: Transform,
    look: Look,
    flight: Flight,
}

commands.spawn_with("Shot", Shot { at, look, flight: Flight { speed: 12.0 } })
```

A field can be another bundle. `.with(bundle)` gives one to an entity that exists.

## Parent and child transforms

A `Query<&mut Transform>` changes the **local** pose. The parent scales the
child's offset, turns it, then adds its own position. XYZ rotations are stored
in degrees and composed as rotations; scale combines independently on each
axis. There is no implicit shear. Roots have the same local and world pose.

```carrot
#[system]
fn drop_charm(poses: Transforms, commands: Commands, charms: Query<Entity, With<Charm>>) {
    for e in charms.iter() {
        if let Option.Some(at) = poses.world(e) {
            let _ = commands.entity(e).detach().in_world(at)
        }
    }
}
```

`.under(parent)` and `.detach()` **keep the world pose**. To keep the
local coordinates instead, use `.under_local(parent)` or `.detach(false)`.
Use `.in_world(pose)` to position an attached entity in the scene or
`.in_local(pose)` to set its parent-relative offset. A world-space operation
under a collapsed (zero-scale) parent is refused and logged, never divided by
zero. A live `Transforms` reader may not share a system with mutable
`Transform` references: read with it and queue writes through `Commands`.

Existing authored scenes and version-1 game saves contain **world** poses.
Sprout converts them on load, so opening the same scene does not move its
objects. Version-2 game saves store local poses. Host frame/view poses are
always world-space; hosts must not apply the parent a second time.

## When systems run

`#[system(Phase.Startup)]` runs once before the first frame. Every frame runs
`Phase.First`, `Phase.Update` (the usual one) and `Phase.Last`. In a phase, systems run
in the order of their files and lines; `after("walk")` and `before("walk")` change
that: `#[system, after("walk")]`. Marks such as `after` are imported from `sprout_game`
like everything else. Systems run one after another. One that
goes through many entities can use several threads with
[`parallel_rows`](../../docs/game-testing.md#parallel-game-systems).

## Already there

| | |
| --- | --- |
| Components | `Transform`, `Look`, `Name`, `Tags`, `Camera`, `Timer`, `Area`, [bodies and joints](#physics), and [every kind of node](#nodes-from-code) |
| Resources | `Time` (`delta`, `elapsed`, `frame`), [`GameTime` and `RealTime`](#pause-and-speed), [`SoundLevels`](#sound-from-code), `Input` (`stick`, `held`, `pressed`, `released`), [`Physics`](#physics), `Random` (`next`, `between`) |
| Events | `Entered` and `Left` from an `Area`, `Rang` from a `Timer`, `AnimationEnded` from an `AnimatedSprite2D`, [`ContactStarted` and `ContactEnded`](#physics) |

A game cannot give a component, resource or event of its own one of these names.
Sprout names the file and line when it does.

## Nodes from code

What a node of a scene is, such as a label, a light or a camera, is a component with
the settings that Studio shows. A system reads and changes it like any other, takes it
away, or gives it to an entity it spawns. The game window shows it in the same frame.

| | |
| --- | --- |
| 2D | `Node2D`, `Camera2D`, `Sprite2D`, `AnimatedSprite2D`, `Label`, `PointLight2D`, `Particles2D` |
| 3D | `Node3D`, `Camera3D`, `Sprite3D`, `DirectionalLight3D`, `OmniLight3D`, `SpotLight3D`, `WorldEnvironment`, `Particles3D`, `Model3D` |
| Surface | [`Material`](#models-and-materials) |
| Screen | `ScreenText`, `ScreenImage`, `ScreenButton`, `ScreenSlider`, `ScreenBar`, `ScreenRow`, `ScreenColumn` |
| Sound | `AudioPlayer`, `AudioListener` |

```carrot
#[system]
fn tell(signs: Query<&mut Label, With<Sign>>, score: Res<Score>) {
    for sign in signs.iter() {
        sign.say(format("Points: {}", score.value.points).as_str())
    }
}

#[system]
fn glow(commands: Commands, input: Res<Input>) {
    if input.value.pressed("use") {
        let _ = commands.spawn("Glow").with(PointLight2D { energy: 3.0, ..PointLight2D.default() })
    }
}
```

An `AnimatedSprite2D` plays a run of the pictures on its sheet. `play(first, frames)`
repeats them and does nothing if they already play, so it can be called every frame.
`play(first, frames, false)` plays them once: the last picture stays and the event
`AnimationEnded` names the sprite. `restart()`, `stop()` and `resume()` do what they say.

Values out of range are brought inside it when they are shown. Of several cameras that
are `current`, the first one counts.

[Lamplighter](../../games/nodes-demo/README.md) uses a label, a light, an animated
sprite, particles and a camera from code. Controls of the screen are in
[game menus and HUDs](../../docs/game-hud.md).

## Models and materials

`Model3D` shows a GLB file of the project with its own textures and materials.
`Material` says what the surface of a shape is like, and replaces the materials of a
model. Both can be given to a new entity, changed and taken away while the game plays:

```carrot
#[system(Phase.Startup)]
fn furnish(commands: Commands) {
    let _ = commands.spawn("Lamp").at(Vec3.new(2.4, 0.5, -6.4)).with(Model3D.new("art/lamp.glb"))
    let _ = commands
        .spawn("Prize")
        .with(Model3D.new("art/crate.glb"))
        .with(Look.new("", 0xffc64a))
        .with(Material { metallic: 0.4, roughness: 0.3, ..Material.default() })
}
```

### Animated characters

A GLB file with joints, morph targets and animations is a character. `Model3D` plays
the animation that `animation` names, and a system says what it wants every frame:

```carrot
#[system]
fn animate(heroes: Query<(&mut Model3D, &Hero)>) {
    for (model, hero) in heroes.iter() {
        model.play(if hero.running { "Run" } else { "Idle" })
    }
}
```

`play` does nothing if that animation already plays, and otherwise fades to it over
`fade` seconds. `play(name, false)` plays it once and holds the last pose. `restart()`,
`stop()` and `resume()` do what they say, and `Model3D.new(file).playing(name)` starts a
new object with one. An empty name is the pose at rest, and so is a name that the file
does not have; the node card in Studio lists the names and says when one is wrong. The
time is part of the game, so equal input gives equal poses. The game does not know how
long an animation is: use a `Timer` for what should happen at its end.
[The room](../../games/room-demo/README.md) has a plant that greets the walker.

| Field of `Material` | |
| --- | --- |
| `color_map` | A picture, multiplied with the colour of `Look` |
| `metallic`, `roughness` | 0 to 1 |
| `metal_rough_map` | Its green is multiplied with `roughness`, its blue with `metallic`, as in glTF |
| `normal_map`, `normal_strength` | Bumps, +Y towards the top of the picture |
| `emissive`, `emissive_strength`, `emissive_map` | The light it gives off, `0xrrggbb` |
| `opacity` | Below 1 it is see-through |
| `pixelated` | Hard pixel edges |

A model is as large as in its file, times the scale of the entity. Files are read in the
background and appear when they are ready. A changed file is read again while the game
plays. In place of a missing one there is a checkered cube, and the log says why.

What a file may hold:

- GLB (glTF 2.0 binary), or `.gltf` with its local buffers and pictures beside it inside the
  project. Absolute paths, parent traversal, links outside the project and network URLs are
  refused. Pictures may be PNG, JPEG or KTX2. Meshopt, Draco geometry and KTX2/Basis textures
  are read; when a required decoder is unavailable, the message says to install that provider or
  re-export without the compression.
- Vertex colours, normals, UVs, per-map texture transforms, unlit materials and HDR emissive
  strength are drawn. Joints, morph targets and animations make it a
  [character](#animated-characters).
- Optional unknown extensions and `extras` are skipped with a logged note instead of refusing
  the model.
- The single live-model limit profile is `ModelReadLimits.new()` in
  [the importer README](../asset_import/README.md#project-model-files): 1,000,000 vertices and
  triangles, a 136 MiB GLB (4 MiB JSON), 128 MiB of external sidecars, pictures up to 4096
  pixels a side and a 256 MiB decoded picture budget. Static parts above 200,000 triangles are
  split; larger skinned parts must be split before export. The eager packed-asset cooker keeps
  its separate 8 MiB artifact ceiling.

Models and materials are drawn in 3D scenes only. Metal reflects lights but not its
surroundings, so a `metallic` of 1 looks dark. [Crate room](../../games/room-demo/README.md)
uses all of this.

## Sound from code

Play a sound once with `commands.play`:

```carrot
let _ = commands.play(SoundCue.new("sound/jump.wav"))
let _ = commands.play(SoundCue.new("sound/hit.wav").volume(0.6).pitch(1.2).on("ui"))
let _ = commands.play(SoundCue.new("sound/splash.wav").at(there.position, 5.0))
```

Music, and anything else that goes on, is an `AudioPlayer` on an entity. It ends with
the entity:

```carrot
let _ = commands.spawn("Music").with(AudioPlayer.new("sound/theme.ogg", 0.5))

#[system]
fn calm(players: Query<&mut AudioPlayer>, game: Res<Game>) {
    for music in players.iter() {
        if game.value.over && music.playing {
            music.fade_out(2.0)
        }
    }
}
```

| | |
| --- | --- |
| `play()`, `stop()` | From the beginning; to the end |
| `pause()`, `resume()` | Keep the place |
| `seek(seconds)` | Request a new start, preserving pause/stop. Returns false for negative, nonfinite or over-seven-day offsets |
| `fade_to(volume, seconds)`, `fade_out(seconds)` | Change evenly; `fade_out` stops there |
| `sound`, `volume`, `pitch`, `looping` | Can change while it plays. Another `sound` takes over |
| `fade` | Seconds that every start, stop and change of volume takes |
| `near` | 0 is heard the same everywhere. Otherwise it comes from its entity: fully within this distance, and quieter and from its side beyond |

What has a place is heard by the first current `AudioListener`, otherwise by the camera.
On a 2D scene only the plane counts.

When a clip should change pitch with the game clock, use
`AudioPlayer.follow_time = true` (Studio: **Follow game time**) or
`SoundCue.new("sound/hit.wav").with_game_time()`. This multiplies the original
pitch by the effective game speed, clamped to the mixer range 0.05–8. At speed
zero the chosen voice holds its sample cursor, including music/UI; ordinary
music and UI keep playing. The `GameTime.sounds` switch disables this behavior.
Changing speed while a cue is already playing does not restart it. Long WAV,
Ogg Vorbis, MP3 and FLAC files (including tiny compressed files whose decoded
PCM exceeds the short-clip limit) use bounded streaming decoders on their own
refill threads. For example, `music.seek(1800.0)` requests playback from the
half-hour mark; `music.play()` resets the offset. The requested start is saved
with the component. In linked games, optional campaign audio receipts also save
the exact live mixer cursor and fractional phase for restoration. Slow file
reads stay off the frame and mixing callback.

Every sound belongs to a bus: `effects` (a cue), `music` (a player), `dialogue` or `ui`.
The resource `SoundLevels` holds the volume of each and of `all`.

Sprout plays short WAV, Ogg Vorbis, MP3 and FLAC files through buffered decoding (with a bounded clip-size limit), and long files of those formats through bounded streaming. It loads files
up to 512 KB before they are needed; a larger one starts when it is loaded. Up to 64
sounds are heard at once, and up to 64 cues can start in a frame. Without a sound device
the game goes on and the console says that it is silent. If the device is unplugged,
looping sounds start again with the next one. Tests and `sprout game run` play nothing:
look at `sounds`, `nodes` and `levels` of the `Frame`.

## Physics

What is solid, what falls and what is pushed is said by components. No system has to
look for collisions.

| Component | What it is |
| --- | --- |
| `RigidBody` | A body. `motion` is `Static`, `Kinematic` (goes where its `velocity` takes it, and carries who stands on it) or `Dynamic` (falls and is pushed) |
| `Collider` | Its shape: `Box`, `Sphere` (a circle in 2D), `Capsule` or `Model`. A `sensor` only notices |
| `PhysicsJoint` | Ties its body to `other`: `Fixed`, `Hinge` or `Distance` |
| `CharacterController` | A capsule that walks, climbs steps and slopes and jumps. Its `Transform` is at its feet |

`plane` is `XY` for 2D and `XYZ` for 3D; the two never touch. The resource `Physics` holds
`gravity` and `enabled_layers`. A collider has a `layer` from 0 to 31 and a `mask` of the
layers it touches. In a 3D scene `Collider.shape = Model` takes its shape from the same
object's `Model3D`: static bodies use all placed triangles, and moving bodies use a convex
hull of the same points. Studio's collider card names why a model cannot be used (XY body,
missing `Model3D`, bad file, zero scale, degenerate or over-budget hull) instead of silently
falling back to a box.

```carrot
#[system]
fn steer(players: Query<(&mut CharacterController, &Player)>, input: Res<Input>) {
    for (body, player) in players.iter() {
        body.wish = Vec3.new(input.value.stick().x * player.speed, 0.0)
        if input.value.pressed("jump") && body.grounded {
            body.jump = player.spring
        }
    }
}

#[system]
fn hurt(started: EventReader<ContactStarted>, spikes: Query<&Spike>, log: Log) {
    for hit in started.read() {
        if spikes.has(hit.a) || spikes.has(hit.b) {
            log.info("ouch")
        }
    }
}

#[system]
fn look_down(eyes: Query<&Transform, With<Eye>>, physics: PhysicsQueries, log: Log) {
    for at in eyes.iter() {
        let ray = PhysicsCast.ray(PhysicsPlane.XYZ, at.position, Vec3.new(0.0, -10.0, 0.0))
        if let Result.Ok(Option.Some(hit)) = physics.cast(ray) {
            log.info(format("the ground is at {}", hit.point.y).as_str())
        }
    }
}
```

- Physics runs in fixed steps after the systems of `Phase.Fixed`. Writing a `Transform`
  puts the body there, and writing `velocity` pushes it.
- `ContactStarted` and `ContactEnded` name both entities, `a` and `b`, in no useful order.
- A ray is `PhysicsCast.ray(plane, from, way)`, where `way` is as long as the ray. With a
  `radius` it is a ball that is swept along. `exclude` leaves one entity out.
- `PhysicsQueries.sweep(PhysicsSweep.box(...))` or `.capsule(...)` sweeps a box or capsule
  with a fixed starting turn along a displacement, in 2D or 3D. Turns are in degrees, like
  `Transform`, just as `PhysicsSweep` documents.
- The anchors of a joint are places on its two bodies, in metres from their middles. A
  hinge is at the angle 0 when both bodies are turned alike.
- Bodies keep their speed, sleep, contacts and joints when newer code is swapped in.

The game's `carrot.toml` needs `sprout_game_physics` beside `sprout_game`; Studio adds it
with the first body. It links the native Jolt library, which has to be
[built once](../physics/README.md); a game without bodies stays portable. The generated `app()` installs it, so a `Stage` in a test has it too.

### Tile maps

A **TileMap** node shows a level painted in Studio's
[Tile map pane](../../editor/README.md#paint-a-tile-level). Its place is the top left of
the level, `cell` is the width of a cell in world units, and `layer` is where it is drawn:
up to 0 it is behind shapes, above 0 in front of them. With physics the tiles are solid as
each one says: full, sloped, or one-way, which only holds up what comes from above. Give
the node a `Collider` to choose the layer and mask they are met on.

For a 3D game, set `depth_3d` (3D thickness) to a positive number. Solid
outlines are extruded along local Z, including holes and slopes. Zero uses
ordinary 2D collision; one-way tiles are only supported in 2D. See
[collision thickness and limits](../../docs/tile-lighting.md#collision-thickness-for-3d-games).

Systems read and change the tiles with `Tiles`:

```carrot
#[system]
fn dig(miners: Query<&Transform, With<Miner>>, tiles: Tiles, input: Res<Input>) {
    for map in tiles.maps() {
        for at in miners.iter() {
            if let Option.Some((x, y)) = tiles.at(map, at.position) {
                if input.value.pressed("dig") {
                    let _ = tiles.set(map, x, y + 1, 0)
                }
            }
        }
    }
}
```

Cells count from 0 at the top left and 0 is no tile. A change is drawn and solid from the
same frame on, and saved games and newer code keep it. `TileMap.show(file)` changes to
another level of the project. The level file itself is never written.

[Cliff hop](../../games/hop-demo/README.md) is a 2D platformer on a tile map and
[the room](../../games/room-demo/README.md) a 3D one, both without a line about collision.

## Plugins

A plugin is an ordinary package whose manifest has one keyword. It brings its components,
systems, resources, events, states, observers and bundles to every game that depends on it:

```toml
[package]
name = "sprout_health"
version = "0.1.0"
edition = "2027"
keywords = ["sprout-plugin"]

[dependencies]
sprout_game = { path = "../../game" }
```

Its code is written like that of a game. Sprout writes its `src/lib.ct` as well, with an
`install` function that the generated file of a game calls. To use one, add it to the
dependencies of the game, with Studio's World panel, by hand or with the compiler:

```sh
carrot add --path ../plugins/health
carrot add --git https://example.com/health
```

**Names.** What a plugin brings is called `package.Name` everywhere outside its own code:
`sprout_health.Health` in scenes and saved games, `sprout_health.take_hits` for a system.
So two packages can each have a `Health` or `Rules`, and the game one of its own too. In
code, import it or write its path:

```carrot
priv use sprout_health.{Health, Hit}

#[component, requires(Health)]
struct Hero { speed: f32 }

#[system, before("sprout_health.take_hits")]
fn prick(heroes: Query<Entity, With<Hero>>, hits: EventWriter<Hit>) { /* ... */ }
```

**Settings** are the resources of the plugin. A scene gives them first values in the World
panel, and code changes them like any other: `ResMut<sprout_health.Rules>`.

**Order.** `after` and `before` take a system of the plugin, or its package for all its
systems in the same phase: `#[system, before("sprout_health"), after("sprout_pickups")]`.
Without either, the systems of plugins run before those of the game. States and conditions
work the same way: `while_in("sprout_health.Mode.Calm")`, `run_if("sprout_health.calm")`.

**Switching off.** A scene keeps single systems or a whole plugin from running, and code
does it with `commands.switch("sprout_health", false)`. That counts from the end of the
system on, includes the observers of the plugin, and saved games remember it. To keep even
the `Startup` systems of a plugin from running, do it in one that is `before` them.

A plugin can use other plugins; each is installed once. While you develop, a plugin found
by its `path` is watched, rebuilt and swapped in with the game. Run
`sprout game glue DIRECTORY` before you publish one with git: a game does not write into
packages that it fetched. Limits:

- A plugin and the game have to use the same `sprout_game`. Two plugins of one name, or two
  that use each other, are refused.
- No file of a plugin can have the name of its package.
- Only the game itself can have a `#[save_schema]`.

When removing a plugin in Studio, review its components, resource settings and disabled
systems in the current scene. You can keep them for later, or choose **Remove and clean scene**.
Undo restores the scene settings but does not restore the manifest dependency. Other scenes
and prefabs are not changed by this action.

To install a published plugin in Studio, open **World → Plugins → Add plugin** and enter
its public HTTPS Git address and an exact version tag. Studio inspects that tag, asks
Carrot to resolve the game's dependencies, and records the resolved commit. Installation
does not launch the game. A plugin runs as native game code the next time you start the
game, so only install code you trust. Version tags are never followed automatically.

[`packages/plugins`](../plugins) has two to use or to start from, and
[Thorn Path](../../games/plugin-demo/README.md) is a game with both.

## While it plays

Sprout rebuilds the code when a file changes and carries every entity, component and
resource over by the names of their fields. A new field starts with its default, and a
build that fails leaves the old code running, and Studio's console names the line that
stopped it with a button that opens it. Events nobody has heard yet come along the same
way, and each reader still hears them once.

A field that was renamed or changed its type starts with its default. The console says
which component it was in and which value was dropped.

Sprout owns `src/lib.ct`: it is written again from the annotations. Write in the other
files. `sprout game glue DIRECTORY` writes it without Studio.

## Test

A `Stage` runs without a window. The generated `app()` holds everything the project
has marked:

```carrot
priv use sprout_game.{Controls, Part, Placement, Setup, Stage, Vec3}

priv use lib.app

test "the player follows the stick" {
    let hero = Placement.new("Hero", Vec3.zero()).with(Part.new("Player").with("speed", "2"))
    let mut stage = Stage.new(app(), [hero].to_list(), Setup.new()).unwrap()
    let _ = stage.tick(0.5, Controls.axes(1.0, 0.0)).unwrap()
    assert_eq(stage.view().bodies[0].now.position.x, 1.0 as f32)?
}
```

See the [sample game](../../games/script-demo/README.md) for all of it together.

### Fixed-step simulation

Use `#[system(Phase.Fixed)]` for physics and simulation. The game runs Startup
once, First, zero or more Fixed ticks, Update, then Last. Within Fixed,
`Res<Time>.value.delta` and `.elapsed` are simulation time; Update and Last
see the time of the frame. A slow frame catches up at most eight
60-Hz steps by default. From a headless driver, call
`stage.configure_fixed(10_000_000, 4)?` before the first tick for 100 Hz with a
four-step cap. Remaining *whole* steps are dropped and counted; fractional time
carries forward. Save/reload preserves that remainder, tick number and policy. While the
game runs, [`GameTime`](#pause-and-speed) changes the rate and the limits.

In a draw system, use `Res<FixedTime>.value.alpha` (0 up to, but not including,
1) to blend the previous and current simulation samples. `tick`, `delta`,
`elapsed` and `dropped` are also available. Use the actual fixed samples for
collision and gameplay, not the interpolated draw position.

### Pause and speed

`GameTime` says how fast the time of the game runs. Any system may set it, and it
counts from the next frame on:

```carrot
priv use sprout_game.{GameTime, Input, RealTime, Res, ResMut, system}

#[system]
fn choose_speed(input: Res<Input>, time: ResMut<GameTime>) {
    let mut time = time
    if input.value.pressed("pause") {
        let speed = if time.read().speed == 0.0 { 1.0 } else { 0.0 }
        time.write().speed = speed
    }
    if input.value.pressed("faster") {
        let clock = time.write()
        clock.speed = 10.0
        clock.slow_down = true
    }
}
```

| Field | What it does |
| --- | --- |
| `speed` | 1 is real time, 0 pauses, at most 1000. `Time.delta` is 0 during a pause. |
| `physics`, `animations`, `particles`, `timers`, `sounds` | Whether each follows `speed`. All do at first; the others go on in real time. |
| `steps` | Steps of `Phase.Fixed` in a second of game time, 1 to 100000. It can change at any time. |
| `step_limit` | Most steps in one frame at speed 1; ten times as many at speed 10. |
| `budget_ms` | Milliseconds that the steps of one frame may take, at least one step. 0 is no limit. |
| `slow_down` | What happens at a limit. `false` leaves steps out and counts them in `FixedTime.dropped`. `true` lets the time of the game run slower, so none is lost. |

Systems of every phase run during a pause, except those of `Phase.Fixed`. The
interface, the camera that Sprout moves, and `Input` keep real time. A system that
must do so too reads `Res<RealTime>`: `delta`, `elapsed`, and `speed`, which is
less than `GameTime.speed` while `slow_down` holds the game back.

At another speed sounds keep their pitch. During a pause they stand still and go on
later, except on the buses `music` and `ui`; play the sounds of a pause menu on `ui`.

A saved game has all of this in it. For a save slot, name the resource:
`app.keep_resource("GameTime")`. Studio's own pause, speed and **Next frame** are
apart from it and work with every game.

### Game states

Declare a data-less enum. The first variant is initially active; more than one
independent state can coexist. A system can request a change, but gameplay never
switches modes halfway through a frame.

```carrot
priv use sprout_game.{Commands, Input, Res, State, on_enter, state, system, while_in}

#[state]
enum Screen { Menu, Playing }

#[system, on_enter("Screen.Menu")]
fn show_menu(commands: Commands) {
    let _ = commands.spawn("Start menu").during(Screen.Menu)
}

#[system, while_in("Screen.Menu")]
fn start_game(input: Res<Input>, screen: State<Screen>) {
    if input.value.pressed("start") { screen.request(Screen.Playing) }
}
```

All pending requests are taken once **after Startup, before First**. The last
request for each state wins. The old state's `on_exit("Screen.Menu")` systems
run, its scoped entities and their children are removed, then the new state's
`on_enter` systems run. Requesting the current variant is a no-op. Requests
from enter, exit, or ordinary systems wait until the next boundary.
`while_in` also works on First, Fixed and Last systems.

The World panel lists choices from the source. During Play it shows the
observed state and lets you request a different one; this does not edit the
scene on disk. Live reload keeps active and pending variant **names**, entered
flags and entity scopes. Removing a live variant refuses the new build instead
of silently mapping by ordinal. Try the **Walking** control in Seed Run.

## Player saves are not reload snapshots

`Stage.save()` is the development reload snapshot; it includes transient
state. Named player slots instead persist only registered types the game opts
in. For a manually assembled `App`, call `app.keep_component("Player")` or
`app.keep_resource("Score")` after registration. Use
`app.keep_resource("Volume", SaveArea.Settings)` for a separate, per-player
configuration document. Attach a stable game id and a `SlotStore` using
`app.slot_store(id, store)`.

In a system, `commands.save_slot("checkpoint")` and
`commands.load_slot("checkpoint")` enqueue work for the end of the frame.
`save_settings()` and `load_settings()` use a separate area, defaulting to
the profile `player`. Calls return whether a request was queued; subsequent
storage and validation errors are reported in the frame log with the asking
system's name. Up to 16 requests are serviced per frame in order; an idle
frame does no persistence work. Names are 1–48 lowercase ASCII letters/digits
(then optionally `-` or `_`), never paths.

A slot stores named fields and stable entity ids. Loading replaces opted-in
component membership and values; it never replaces transient components or
resources. A missing persistent entity is recreated with only its saved
components: opt into `Name`, `Look` and `Transform` as needed, or construct
the base scene before loading. Parent relationships and the simulation clock are absent from legacy named
slots; opt into campaign slots below to include them in a player save. New fields start
with their current typed default. Use `app.save_schema(version, converter)` to
rename or transform older saved fields before validation. Format/version/area
or game mismatch, bad checksums, duplicate ids/fields, invalid field values and
capacity errors refuse the whole load without partially applying it. Checksums
detect accidental damage; they're not authentication.

### Large campaign slots

A linked game can call `app.campaign_slots(SlotLimit.new(128 * 1024 * 1024,
300_000).unwrap()).unwrap()` when setting up its `App`. Set the live entity
budget separately with `app.set_entity_capacity(300_000)`. Campaign saves keep
parent edges and engine clocks by default; mark your relationship components,
owned random streams and any other simulation resources as `saved`, or register
them with `keep_component` and `keep_resource`. Turning a campaign option off
does not broaden what a game may load. Old saves still follow their original
membership semantics and do not invent a hierarchy or a clock.

Call `commands.save_with_notes("winter", notes)` to attach bounded title values
and an optional 64×64-or-smaller RGBA8 thumbnail. The default campaign is a
compressed archive. For a human-readable debugging save, use
`commands.save_readable("winter-debug")`, or attach the same metadata with
`commands.save_readable_with_notes("winter-debug", notes)`. Campaign slots
must be enabled first; the larger pretty JSON still obeys the game's selected
byte limit. The native background writer performs either serialization after
the immutable snapshot is taken.

Asking for a save copies the kept values, and ticks pay nothing in between. A
kept type is copied field by field, so give a struct that is a field of a large
kept component or resource `: Clone`; without it that type is written out on the
game's thread as the save is asked for ([measured](../save_io/README.md#campaign-saves)).

```carrot
use sprout_game.{Commands, Param, SlotNotes, SlotPicture}

fn checkpoint(commands: Commands) {
    let notes = SlotNotes {
        unix_seconds: 0, // filled at publication by the native worker
        values: [Param.new("season", "winter"), Param.new("counties", "300000")].to_list(),
        picture: Option.Some(SlotPicture { width: 1, height: 1,
            rgba: [255 as u8, 24, 0, 255].to_list() }),
    }
    let _ = commands.save_with_notes("winter", notes)
}
```

`SlotMenu.replies()` yields a save result only after publication. A successful
`commands.list_slots()` reply contains the bounded menu catalog; inspect each
row's `name`, `bytes`, `notes.unix_seconds`, `notes.values`,
`notes.picture` and `problem`. Use `commands.rename_slot("winter", "archive")`
or `commands.delete_slot("archive")` to queue a host operation. Confirm its
reply instead of assuming submission succeeded. A native player or script
host starts one background writer lazily and allows two outstanding writes;
attempts to edit a busy slot refuse without risking the previous file.
A custom store still receives text through `SlotStore`, or can use
`Stage.freeze_slot()` and `SlotPack.encode_text` / `encode_readable` explicitly.
Large compressed or readable file loads replace the stage only after typed
content and its parent graph pass validation. For the native round-trip and
performance command see [the save adapter](../save_io/).


### Configure the generated Studio App

Use one `#[app_setup]` function if the game's generated App needs a larger
entity budget, campaign slots, or a deterministic networking protocol. Sprout
calls the function after registering the game's annotated types. A setup error
appears in the host instead of panicking. Do not edit the generated `lib.ct`.

```carrot
use sprout_game.{App, SlotLimit, app_setup}

#[app_setup]
fn configure(app: &mut App): Result<(), String> {
    app.set_entity_capacity(300_000).map_err(|why| format("{}", why))?
    app.campaign_slots(SlotLimit.new(128 * 1024 * 1024, 300_000)?)
}
```

A multiplayer game can call `app.lockstep_protocol<Orders>(2, 20_000_000)`
from the same hook. This chooses the game's typed input and clock, not the
network address or credentials, which stay with the host.

## Player controls

In a system with `input: Res<Input>`, `input.value.player(0)` is the keyboard,
pointer and touches; connected pads have separate player IDs. Query
`player.value("throttle")`, `player.label("jump")` or
`input.value.player_pressed(id, "jump")`. There is no pad slot assigned by
list order. Both sticks, both triggers, mouse buttons, scroll units and touch
edges are data, not window handles. See [coordinates, persistent rebinding,
vibration, and testing](../../docs/game-input.md).
### Screens

A function marked `#[view]` makes a whole screen from what it reads, and a file
`screens/NAME.screen.json` holds one:

```carrot,ignore
#[view]
fn purse(money: Res<Money>): Ui {
    Ui.column([
        Ui.text(format("{} coins", money.value.coins).as_str()),
        Ui.button("Give one away").sends(&Give { coins: 1 }),
    ])
}
```

`Screens` opens, closes and fills them, and an `EventReader<Give>` hears the button. See
[the guide](../../docs/game-screens.md) and `games/screens-demo`. `Ui.table` shows lists, tables and
trees with up to 100,000 rows that the player sorts, searches and folds: `games/realm-demo`.
`Ui.rich` shows text with styles, icons and links, `Markup` reads it, and `Language` writes numbers
and dates for the player. `.tip("income/7")` gives anything a tooltip that the view `income` makes when
the player looks: [tooltips](../../docs/game-screens.md#tooltips). `Ui.window`, `Ui.dialog`, `.menu`,
`.drags`, `.takes` and `.shortcut` are for [windows, menus and dragging](../../docs/game-screens.md#windows-and-dialogs).

### Textures, meshes and shaders

`Graphics` makes textures, data buffers and meshes, and changes parts of them:

```carrot,ignore
let owners = graphics.texture(256, 128, TextureKind.Whole)
let _ = graphics.set(owners, 10, 20, 7)
shading.set_texture("owners", owners)
```

They are freed with the last object that uses them. `ShaderMaterial` draws an object with a
WGSL file of the project. See [the guide](../../docs/game-drawing.md) and `games/atlas-demo`.

### Data files

The entries of a struct with `#[data]` are files of the project, `data/**/*.data.json`:

```carrot,ignore
#[data]
struct Crop { title: String, price: i32 }

#[system]
fn sell(plants: Query<&Plant>, crops: Data<Crop>) {
    for plant in plants.iter() {
        let price = crops.get(plant.crop).map(|c| c.price) orelse 0
    }
}
```

`DataId<Crop>` in a component, resource or entry names one. `Files` reads text, tables and
pictures from the same folder. See [the guide](../../docs/game-data.md) and `games/data-demo`.

### Groups and run conditions

A condition is a normal boolean function with the same typed parameters as a
system. A group can define its own condition and ordering. The World panel
shows both and lets you switch a whole group off without changing each member.

```carrot
priv use sprout_game.{Input, Log, Res, condition, in_group, run_if, system, system_group}
priv use sprout_conditions as gates

#[condition]
fn has_input(input: Res<Input>): bool { input.value.held("run") }

#[system_group, run_if(gates.has_input)]
struct Running {}

#[system, in_group("Running")]
fn sprint(log: Log) { log.info("running") }
```

Sprout generates the `sprout_conditions` module while writing the glue. Another
module can import `sprout_conditions.has_input` and write `run_if(has_input)`
directly. The quoted form `run_if("has_input")` is also checked in preflight.

Use `after("Input")` or `before("Physics")` **on a group** to order it relative
to other groups. Systems still sort relative to other systems in the same
phase. An individual system may also have its own `run_if("name")`; this runs
only if its group already passed. A group's predicate is evaluated once per
phase or fixed substep, not once per member. Unknown names, duplicate items and
cycles include their source file and line in the glue/Studio preflight.

### Private memory, optional resources and grouped parameters

`Local<T>` holds one private, mutable value per **system and concrete type**.
Use `*count.value += 1` for `Local<u64>`. It starts from `Default`; the type
must also implement `Serialize` and `Deserialize`. A successful live reload
restores the value by named system and type path, never schedule order.
Renaming the owner or changing the type starts a fresh local; an incompatible
payload for a retained type rejects the candidate build. Locals are never part
of authored scene or player-save data.

```carrot
priv use sprout_game.{Commands, Local, Log, Res, resource, system, system_params}

#[resource(optional: true)]
struct Bonus { points: i32 }

#[system_params]
struct Round { rounds: Local<u32>, bonus: Option<Res<Bonus>>, log: Log }

#[system]
fn report(p: Round) {
    *p.rounds.value += 1
    if let Option.Some(bonus) = p.bonus { p.log.info(format("Bonus: {}", bonus.value.points).as_str()) }
}
```

Install or replace an optional resource with `commands.insert_resource(Bonus {
points: 20 })`, and remove it with `commands.remove_resource<Bonus>()`. Changes
are deferred until the calling system returns, so current borrows stay valid.
Ordinary required resources and built-in resources cannot be removed through
Commands. `Option<ResMut<T>>` is available too and obeys the same alias checks.
An unregistered type can be used as a temporary resource, but you must mark it
`#[resource]` or `#[resource(optional: true)]` to preserve it on reload.

There is no eight-argument limit on annotated systems. `#[system_params]`
bundles can nest; all fields participate in the same access check. For an
operation that needs raw ECS access, a system can take just `world: Exclusive`
and bind `let mut world = world`. It must not take any other parameter, and the
World panel labels it **Exclusive**. `world.give(entity, component)` gives or
replaces a game component immediately; a newly added component brings the
requirements it was registered with, including transitive defaults. Replacing
it does not restore a requirement you deliberately removed. The raw
`world.world().add(...)` is just the ECS operation, so it does not install game
requirements. Use commands and typed parameters for normal gameplay.

### Generated player-save wiring

For games using generated wiring, simply mark your types:

```carrot
use sprout_game.{resource, saved, setting, save_schema, SlotData}

#[resource, saved]
struct Score { seeds: u32 }

#[resource, setting]
struct Preferences { volume_percent: u32 }

#[save_schema(2)]
fn upgrade(old: &mut SlotData): Result<(), String> {
    if old.schema == 1 {
        for resource in old.resources.iter_mut() {
            if resource.name.as_str() == "Score" {
                for field in resource.fields.iter_mut() {
                    if field.name.as_str() == "collected" { field.name = "seeds".to_string() }
                }
            }
        }
    }
    Result.Ok(())
}
```

Studio and `sprout game` automatically derive the stable namespace from the
manifest package name, not the source checkout or library filename. The native
host does the filesystem work **outside the guest library**; games with no slot
operations still use one guest round trip per frame. A linked native game can use
`sprout_save_io.DiskSlots` explicitly. See [storage and durability](../save_io/)
and [the two-process Seed Run example](../../games/script-demo/#continue-a-saved-run).

In the browser, call the same `Commands` methods. The page grants one game's
namespace access to Web Storage; it does not expose the origin's storage object
to the game. The [browser setup and runnable check](../../spikes/save-web/)
show how. Missing or denied storage, quota overflow, a future schema and corrupt
contents are errors, never grounds to erase the last good save.

### Directed relationships

A `#[relation]` is an ordinary component with one `target: Entity` field.
Sprout generates its registration, maintains the reverse index when a system
changes that field, and updates the index before the next system. It does not
serialize the reverse index. Example:

```carrot
priv use sprout_game.{Entity, Log, OnDespawn, Relations, relation, system}

#[relation(on_target: OnDespawn.Cascade)]
struct Follows {
    target: Entity,
    gap: f32,
}

#[system]
fn check_followers(links: Relations<Follows>, log: Log) {
    let leader = Entity { id: 8 }
    let followers = links.sources(leader)
    for follower in followers.iter() {
        if links.target(follower) == Option.Some(leader) {
            log.info("follower is still linked")
        }
    }
}
```

With the default `Unlink`, losing the target removes the edge component from
its surviving owner. `on_target: OnDespawn.Cascade` despawns the owner too;
`on_source: OnDespawn.Cascade` instead despawns the target if the owner dies.
Policies apply transitively and terminate on cycles. `Entity { id: 0 }` is
unbound. `links.ordered(selection)` puts selected targets before their
sources, omits absent/duplicate entities, and returns an error on a cycle.

Use `stage.spawn_prefab(placements, offset)` for a fresh instance of authored
placements with distinct, nonzero template IDs. Internal hierarchy and relation
targets are remapped even when a target occurs later in the template. An
external target is preserved only if it exists. Invalid graphs, out-of-range
IDs and singular parent transforms are rejected before creating anything.
The returned entity list is in template order; `offset` defaults to zero.


To exercise the full native path (generate glue, compile, load, reload and
check the relation again), run from the Sprout workspace with the pinned
`carrot` on PATH:

```sh
carrot run packages/script_host --example relation_game --locked --offline -- packages/game
```

## React only to work that changed

```carrot
#[system]
fn refresh_ui(new: Query<Entity, Added<Health>>,
              dirty: Query<(Entity, &Health), Changed<Health>>,
              gone: Removed<Health>, settings: Res<Settings>) {
    for entity in new.iter() { show_bar(entity) }
    for (entity, hp) in dirty.iter() { set_bar(entity, hp.value) }
    for entity in gone.read() { hide_bar(entity) }
    if settings.changed() { recolor_bars(settings.value) }
}
```

Insertion also counts as a change. Merely fetching a mutable component or a
`ResMut<T>`, reading it, or leaving its final value unchanged does not. Filters
compose with `With` and `Without` and apply to exact `get`, `single`, `has`,
`count` and iteration. `Res.changed()` and `ResMut.changed()` refer to the
start of this call. Each system and condition owns its own window: an earlier
reader sees a later write next time, whereas a later reader sees it this frame.
Disabled systems keep their unread removals across frames and reloads. Reading
a removal queue twice in one invocation consumes it only once. Removed records
carry the original persistent entity ID, even after despawn. Multiple writes
to a component within one system are coalesced using its final value. A removal
followed by reinsertion reports both operations.

An unused `ResMut` or a call to `read()` does not even compare the resource.
Call `write()` only in a branch which needs a mutable loan. If the final value
is unchanged, readers still do not see a change. **World** shows the last
frame's resource comparison count and time. When migrating from `.value` on a
`ResMut`, replace reads with `read()` and write through a mutable binding:
`let mut stock = stock; stock.write().count += 1` (one statement per line).
`Res<T>.value` is unchanged.

Ordinary fields are compared by value; for opaque component internals,
implement `ChangeKey.change_key()` using a stable lossless representation.
When a large resource knows which row changed, `TrackedRows<T>` maintains a
position-sensitive key from those edits instead of rescanning the list. Use
`stock.write().rows.edit(index, |row| { row.count += 1 })`, and inspect with
`stock.read().rows.get(index)`. Its save shape is a plain list; row keys are
rebuilt from the saved values. A resource with a custom serializer should
implement `ChangeKey` using the row key and its other relevant fields. See
`games/realm-demo` and `carrot run packages/game --example resource_cost --locked --release`.

`Stage.resource_comparison()` returns the count and nanoseconds spent comparing
resources since the start of the last frame; `Stage.inspect()` carries that
same sample to Studio, where **World** prints `Resource comparisons: count ·
time`. A game can log `write()` only after deciding a change is needed, or use
`TrackedRows.edit()` so the key updates from the touched row instead of a full
scan.

### Measuring resource comparison cost

[`packages/game/examples/resource_cost.ct`](examples/resource_cost.ct) runs
10 systems over 10,000 rows in five matched cases: an unused `ResMut`, a
read-only `ResMut`, an eager mutable `write()` loan, one flat edit (full
resource keys), and one `TrackedRows.edit` (incremental keys). It prints median
and p95 frame time plus median sampled comparison time over 61 frames. Use the
same compiler, profile and host for comparisons:

```sh
git rev-parse HEAD
carrot --version
carrot run packages/game --example resource_cost --locked --release -j1
```

The unused and read-only cases must report `0 comparisons/frame`; the other
three report 10 comparisons/frame. This is a headless CPU Stage workload, not a
graphics or reference-PC measurement. The current local Linux figure (Carrot
`21d84931de7f`, cloud x86-64 host) is in [docs/progress.md](../../docs/progress.md#resource-change-windows-198);
a reference-PC receipt is still open and should be recorded with its host and
compiler identity rather than inferred from another machine.

No OS or GPU is required for the [runnable headless example](examples/changes.ct):

```sh
carrot run packages/game --example changes --locked --offline
carrot test packages/game --locked --offline
```

The example grows, observes, reloads and despawns a tomato. It asserts the
four resulting `added / changed / removed` counts: `1/1/0`, `0/1/0`,
`0/0/0`, `0/0/1`.

For the live-module check, run
`carrot run packages/script_host --example change_reload --locked --offline -- games/script-demo`.
It builds and opens **two** native game libraries, disables one reader, removes
Player from entity 42, swaps the live library and re-enables it. On Linux x64
the new library reported exactly `player changes: 0/0/1 id=42` and then
`player changes: 0/0/0 id=0`. That is a native Linux test, not a Windows,
Apple Silicon, browser or device runtime claim.

### Scene changes and named prefabs

Build a `SceneLibrary` in your host (or pass the one authored in Studio).
Each `NamedScene.new("Wood", placements)` contains authored objects with
distinct, nonzero template IDs. Store levels in `book.scenes` and reusable
object graphs in `book.prefabs`. `book.start = "Menu".to_string()` chooses
the startup scene; assign `setup.library = Option.Some(book)` before
`Stage.new(app, inline_scene, setup)`. With no library or start name the
inline scene still works.

A system can switch scenes or configure one prefab instance:

```carrot
priv use sprout_game.{Commands, Part, Vec3}

fn enter_forest(c: Commands) {
    let _ = c.change_scene("Wood")
    let _ = c.add_scene("Rain") // another scene beside it
    let _ = c.prefab("Moth")
        .at(Vec3.new(12.0, 3.0))
        .with_part(1, Part.new("Health").with("hp", "25"))
        .spawn()
    // Later: c.remove_scene("Rain"). A simpler default spawn is c.spawn_prefab("Moth").
}
```

Component changes address template IDs and apply only to that copy. Partial
`with_part` patches preserve unmentioned fields. `with(template_id, MyComponent {...})`
accepts a complete typed component; `without(template_id, "Health")` removes one.
Scene graphs are self-contained; prefabs may refer to a live external target.

Requests take effect in issue order after the system returns. A switch
replaces all mounted entities without replacing resources, system locals,
clocks or readers; removing a layer leaves the primary scene alone.
Invalid transitions keep the old world and report an error tagged with the
requesting system. Hot reload keeps the catalog, each live object's membership
and IDs, and the active/additive names. `Stage.mounted_scenes()`,
`scene_entities(name)` and `Frame.scene_revision` expose this to a host.

## React to lifecycle and entity events

```carrot
#[observer]
fn place_health_bar(added: OnAdded<Health>, hp: Query<&Health>, log: Log) {
    if let Option.Some(value) = hp.get(added.entity) {
        log.info(format("health starts at {}", value.current).as_str())
    }
}
#[observer]
fn choose(note: OnEvent<Activate>, menus: Query<&Menu>, commands: Commands) {
    if menus.has(note.current) {
        commands.entity(note.current).with(Open {})
        note.stop()
    }
}
```

- `OnAdded<T>`, `OnRemoved<T>` and `OnDespawned` receive the original
  persistent entity ID. Component replacement is not insertion. Subtrees
  despawn child-first; component removals precede each entity's despawn.
- `EventWriter<Activate>.send_to(button, Activate { ... })` delivers at
  `button` first and then up its parent chain. Pass `false` as the third
  argument to deliver only to the target. `note.target` never changes;
  `note.current` is the current step. `stop()` finishes peers at that step
  but skips the rest of the route. Targeted events do not also broadcast.
- The trigger is a typed system parameter. Queries, resources, locals, logs,
  commands and parameter bundles otherwise work as usual. Register manually
  with `app.observe("name", function)`, or let `#[observer]` generate it.
  Exactly one trigger is required. Studio's **World → Observers** lists
  the trigger and opens its declaration.
- Observer order is registration order (file/declaration order in generated
  games). Deferred commands apply between callbacks. New signals wait at the
  back of the queue, not on the current call stack. A chain stops and logs
  an error after 1,024 signals or 4,096 callbacks at a single boundary.

The [Seed Run observers](../../games/script-demo/src/observers.ct) can be run
in a native game without a display:

```sh
carrot run packages/script_host --example observers --locked --offline -- games/script-demo
```

The example checks registration, component insertion and the ordered route
`Player(42) → Garden(99)`. Additional game tests check stopping, peer order,
target-only delivery, removal/despawn order, and deliberate feedback cycles.

The queue also bounds unpublished targeted messages and the combined size of
their ancestor routes. An over-limit game reports a visible diagnostic even
when its ordinary log is full, drops the remaining chain, and can continue.
Pending structural notifications (for instance an editor removal made between
frames) survive a hot reload without replaying the reconstructed world.

For instrumentation, `stage.change_stats()` reports mutable candidates and
actual value snapshots. In the repeated-borrow regression, 1,024 mutable
lookups of one unchanged tracked row cause **one** final value comparison and
zero `Changed<T>` matches. These are operation counts, not frame-rate claims.

An observer may take `Exclusive` as its **only** non-trigger parameter; it
cannot also borrow an overlapping query or resource. The trigger payload
belongs to the dispatcher, not the ECS world.


### Choosing the live entity budget

A stage reserves 16,384 generational handle slots by default. Larger simulations
can set a different hard limit (1 to 1,000,000) **before** constructing the stage:

```carrot
let mut app = App.new()
app.set_entity_capacity(100_000)?
let mut stage = Stage.new(app, .new(), Setup.new())?
```

Set the same or a sufficient capacity when registering the app for reload;
restoring more live entities than it permits fails rather than dropping entities.
The world reserves handle storage at startup but allocates component storage
as needed. Set `app.set_entity_capacity(300_000)?` for a 300,000-object scene;
files still have a hard 300,000-entity ceiling (`sprout_core.MAX_CONTENT_ENTITIES`),
128 MiB of scene JSON, and a separate total for named assets. Host transport and
save encoding have their own byte limits. Smaller games keep the same default.

Use `commands.spawn_data("Province").with(Province { ... })` for entities
which are only simulated. They still have a stable ID, name, components and
relationships, and can be found in World; they have no default `Transform` or
`Look`, so the picture diff never visits their archetype rows. Give a data
entity a `Transform` when it should become a picture-space object (including
cameras, lights and guides). Removing the transform takes away only that
presentation row, not the entity or its saved data. World caches its ID index
across pages until entities or component membership actually change.

## Deterministic simulation

Use [fixed-point amounts, seeded streams, and state traces](../../docs/guide/deterministic-games.md) to compare a game tick by tick across machines.

### Authoritative fixed turns

In a deterministic match, register a `LockstepMessage` input type and the same
seat count and integer tick duration on every peer. For example,
`app.lockstep_protocol<Orders>(2, 20_000_000)` declares a 50 Hz two-seat match.
A fixed system receives `TurnInputs`: `tick()` is the accepted authority tick,
`seats()` is the configured seat count, and `input<Orders>(seat)` is a validated
command (or `None` if the authority chose neutral input). Seats arrive in index
order, not arrival order. Gameplay must never trust the seat named within a
packet; bind seat assignments to authenticated connections in the host.

The host calls `Stage.tick_lockstep(turn)` (linked games) or
`ScriptLibrary.tick_lockstep(turn)` (loaded game code) exactly once per turn.
Malformed, stale, skipped, or out-of-range turns fail before changing the
stage. It is an error to advance an active match with wall-clock ticks. Wait
and present the last frame in the host while a peer is late. Ordinary Studio
play can still use local frames before its first authoritative turn. The host
also owns connection setup, display timing, and checkpoint/catch-up flow.

The built-in native physics adapter is not used in authoritative ticks. Put
match logic in deterministic fixed systems and compare only explicitly shared
game state, not local UI, audio or graphics output. Player data and simulation
code still have to match across peers. Save/restore retains the fixed clock;
loading replay data is not a substitute for negotiating compatible versions.

### Layered model animation

A model can blend a second animation independently over a named bone and
its descendants. This example keeps the base walk going while changing only
the upper body:

```carrot
#[system]
fn wave(models: Query<&mut Model3D>) {
    for model in models.iter() {
        model.play("Walk")
        let _ = model.play_layer("Wave", "Arm", 0.8)
    }
}
```

The layer has its own `layer_time`, `layer_speed` and `layer_looping`.
`play_layer` with the same clip does not restart its clock; `clear_layer`
removes it without restarting the base. Pausing the model holds both.
Studio exposes the same fields for preview. An empty mask blends the whole
pose, including morph weights; a named subtree preserves base morphs.
Missing or non-unique bone names never apply a layer to an arbitrary joint.

### Authored animation states

States and transitions are ordinary serializable data. Attach
`AnimationStates` next to a `Model3D`; the engine applies its `state` and
`trigger` values before advancing the model clock, including on fixed
root-motion ticks:

```carrot
let states = AnimationStates.new(
    List.from([
        AnimationState.new("Sway", "Sway", 1.0, true),
        AnimationState.new("Hop", "Hop", 2.0, false),
    ]),
    List.from([
        AnimationTransition.new("Sway", "Hop", "greet", 0.15),
        AnimationTransition.new("Hop", "Sway", "calm", 0.25),
    ]),
    "Sway",
)
let _ = commands.spawn("Plant").with(Model3D.new("art/sapling.glb")).with(states)

#[system]
fn greet(plants: Query<&mut AnimationStates>) {
    for states in plants.iter() {
        states.request("greet") // or states.go("Hop")
    }
}
```

A transition matches `from` or any-state, its `trigger` and the highest
`priority`; ties keep the earliest record. Its `fade` becomes the model's
cross-fade duration, and the target state supplies clip, speed and looping.
An empty `initial` starts at the first state. `request("...")` queues a trigger
for the next engine update; `go("...")` changes state directly. Invalid or
duplicate saved data is refused without changing the model. Studio lists the
same component as built-in data so scenes can author and edit the graph.

For custom rendering/attachments, the imported `Character` also exposes
`bone_transform(&pose, "Hand")`, a model-space transform that can be composed
with the owner entity's world transform. Model3D.attach adds an optional
rigid prop to a named bone; its final visual pose respects masking, aiming,
and the in-place root. The root-motion integration below can move the
owner or its CharacterController.

### Root motion that belongs to the game

Use `Model3D.in_place("Root")` to hold a unique top-level bone's translation
in the visual pose. A separate `RootMotion` component supplies the actual
model-space translation data. It is saved with the game, not inferred from
GPU frames or read from a model file by the simulation.

```carrot
// Two metres of model-local forward movement per one-second Walk loop.
let motion = RootMotion.new(List.from([
    RootMotionClip.linear("Walk", "Root", 1.0, Vec3.new(0.0, 0.0, -2.0)),
]))
let _ = commands.spawn("Walker")
    .with(Model3D.new("art/walker.glb").playing("Walk").in_place("Root"))
    .with(motion)
    .with(CharacterController.default())
```

The example assumes this displacement matches the model's actual Walk
translation. For real imported files, use the authoring helper
`sprout_game_physics.root_motion_clip(&character, "Walk", "Root")` once
when generating scene data. It preserves the authored root keys, duration,
step/linear/cubic interpolation, and tangents; it does not sample a
rendering library or need a solver to extract motion. Store the resulting
`RootMotionClip` values in the `RootMotion.clips` component. Rebuild that
data when replacing the animation asset. A mismatched root name, duplicate
clip, or invalid active curve is an error. A clip with no configured motion
does not move the entity.

The base and outgoing fade translation velocities blend on the fixed clock.
Layer overlays and limb aiming cannot re-add root translation. Reverse
playback and one-shot end poses use signed intervals, including loop wraps.
The opted-in model clocks follow the **physics** time domain, not the
independent visual animation clock. Ordinary visual-only models continue
to follow the latter. Native physics is not authoritative lockstep, so
this automatically consumed root-motion path is not a lockstep gameplay
mechanic.

Without a physics body, all three translation axes move the owner's local
Transform, including its rotated and scaled basis. With a
CharacterController, the horizontal world displacement divided by the
fixed step is added to the controller's authored velocity wish for this
solver step only. Collision, gravity and jumps remain the solver's job;
blocked movement is not accumulated as debt. The stored wish is never
overwritten. A rigid body cannot also consume this automatic root motion.

Studio exposes **In-place root** on the model node and proposes unique
top-level bone names. The portable RootMotion component's typed clip/key
data can be authored with ordinary reflected component fields or generated
in code. The scene preview samples the same in-place pose. A malformed
or missing visual bone leaves the existing animated pose visible rather
than guessing a different bone. Keep authored clip data and visual asset
names in sync.
