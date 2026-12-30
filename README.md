# Sprout

A 2D and 3D game engine written in [Carrot](https://github.com/RicardoMilos7/carrot).
The project is at the foundation stage, not a released engine. The
[engine plan](ENGINE.md) defines the milestones and acceptance gates. Follow the [roadmap](docs/roadmap.md) and [verified progress](docs/progress.md).
See the [changelog](CHANGELOG.md), [release policy](docs/release-policy.md),
[contributing guide](CONTRIBUTING.md) and [third-party notices](docs/third-party-notices.md).

The first package, `sprout_core`, has no package dependencies. Its fixed-step
clock lets a game or headless replay supply elapsed nanoseconds and choose how
many simulation steps may run per frame. Excess full steps are reported, not
left in an unbounded queue.

With the [pinned compiler](docs/development.md):

```sh
carrot test . --workspace
carrot run packages/core --example fixed_clock
# ticks 3; dropped 2; remainder 3000000 ns
```

[Core source](packages/core/src/clock.ct) · [Runnable example](packages/core/examples/fixed_clock.ct) · [Development setup](docs/development.md)

## Make a game

Start with the [2D platformer](docs/guide/cliff-hop.md) or [third-person 3D puzzle](docs/guide/crate-room.md). The [game-making guide](docs/guide/README.md) takes you from the Project Hub to an exported desktop build.

## Try Sprout Studio

The native Radish editor has a dark workspace by default with
responsive 2D/3D/tile tabs, a dockable hierarchy and reflected Inspector,
searchable asset tools, multi-object edits, undo/redo and isolated fixed-step
preview. See the [editor guide](editor/README.md).

```sh
carrot run editor/desktop --locked -- --project editor/demo
# Or capture the actual UI without a desktop display:
carrot run editor/desktop --locked -- --project editor/demo --capture studio.png
```

[![Actual native editor offscreen capture](editor/studio-3d.png)](editor/README.md)

Real GPU rendering, native Jolt simulation, and CPU hot-path timing are
tracked separately from physical device and hosted CI validation.

## Play Fern Terrace

An original low-poly native Jolt 3D platform adventure. Collect three gold
seeds, jump the middle terrace and reach the gate. The [game guide](games/fern-terrace/README.md)
explains native setup and the replay/offscreen acceptance checks.

[![Actual software GPU victory frame](games/fern-terrace/docs/won.png)](games/fern-terrace/README.md)

## Make a game

Write components, systems, resources and events in Carrot and mark them with an
annotation; Sprout glues them together. Studio shows how they fit, sets their values and
makes new ones, and edited code takes over while the game runs.

```carrot
#[component]
struct Player {
    speed: f32,
}

#[system]
fn walk(players: Query<(&mut Transform, &Player)>, input: Res<Input>, time: Res<Time>) {
    for (at, player) in players.iter() {
        at.position = at.position + input.value.stick().scaled(player.speed * time.value.delta)
    }
}
```

```sh
sprout game new my_game --engine path/to/Sprout
sprout game run my_game --watch
```

Or open the folder in Studio and press **Play**.

[![The World panel of Sprout Studio](editor/studio-world.png)](editor/README.md#make-a-game)

[Game API](packages/game/README.md) · [Studio guide](editor/README.md#make-a-game) · [Sample game](games/script-demo/README.md)

## License

Sprout is [MIT licensed](LICENSE). Bundled dependencies and assets keep their own
[third-party notices](docs/third-party-notices.md).

## Available packages

- **Foundation & Runtime:** `sprout_core`, `sprout_math`, `sprout_jobs`, `sprout_ecs`, `sprout_schedule`, `sprout_app`, `sprout_reflect`, `sprout_commands`, `sprout_scene`, `sprout_input`, `sprout_window`
- **Rendering & Media:** `sprout_render`, `sprout_render2d`, `sprout_render3d`, `sprout_render_advanced`, `sprout_render_trace`, `sprout_clusters`, `sprout_shader_graph`, `sprout_vfx`, `sprout_audio`, `sprout_acoustics`, `sprout_ui`, `sprout_screens`, `sprout_game_shader`, `sprout_accessibility`
- **Physics, Animation, AI & World:** `sprout_physics` (native Jolt 2D and 3D), `sprout_game_physics` (the same for game code), `sprout_physics3d` (portable preview), `sprout_animation`, `sprout_ragdoll`, `sprout_nav`, `sprout_ai`, `sprout_vehicles`, `sprout_characters`, `sprout_world_sim`
- **Assets, Streaming & Networking:** `sprout_assets`, `sprout_asset_import`, `sprout_asset_io`, `sprout_asset_watch`, `sprout_asset_stream`, `sprout_streaming`, `sprout_net`, `sprout_net_link`, `sprout_game`, `sprout_data`, `sprout_script_host`, `sprout_script_abi`, and the [plugins](packages/plugins/README.md) `sprout_health` and `sprout_pickups`
- **Authoring, Editor, CLI & Live Ops:** `sprout_editor`, `sprout_editor3d`, `sprout_editor_play`, `sprout_editor_desktop`, `sprout_player`, `sprout_game_scene`, `sprout_export`, `sprout_level2d`, `sprout_remote`, `sprout_sequencer`, `sprout_procgen`, `sprout_devtools`, `sprout_diagnostics`, `sprout_l10n`, `sprout_patching`, `sprout_build_cache`, `sprout_playtest`, `sprout_templates`, `cli` (`sprout`)
- **Samples & E2E Verification:** `games/pong`, `games/pong-desktop`, `games/platformer`, `games/platformer-desktop`, `games/sprites-demo`, `games/mesh-demo`, `games/aa-demo` (every way to smooth edges), `games/trace-demo` (every tier of traced light), `games/clusters-demo` (rocks of half a million triangles), `games/physics3d-demo`, `games/script-demo`, `games/nodes-demo`, `games/hop-demo` and `games/room-demo` (physics as components), `games/plugin-demo` (two plugins), `games/screens-demo` (screens made by code and by a file), `games/realm-demo` (a table of 10,000 provinces and a tree), `games/atlas-demo` (textures, buffers, meshes and shaders of the game), `games/data-demo` (items, prices and a map in data files), `games/net-demo` (tag over the network), `games/animation-bench`, `games/agent-e2e` (headless agent & newcomer E2E verifier)
