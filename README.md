# Sprout

A 2D and 3D game engine written in [Carrot](https://github.com/RicardoMilos7/carrot).
The project is at the foundation stage, not a released engine. The
[engine plan](ENGINE.md) defines the milestones and acceptance gates. Follow the [roadmap](docs/roadmap.md) and [verified progress](docs/progress.md).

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

## Write game scripts

Scripts are Carrot structs attached to scene entities. Edit one while the game
runs and the new code takes over with the game's state intact.

```sh
sprout script new my_scripts --engine path/to/Sprout
sprout script run my_scripts --watch
```

Or open the folder in Studio and press **Play**.

[Script API](packages/script/README.md) · [Sample game](games/script-demo/README.md)

## Available packages

- **Foundation & Runtime:** `sprout_core`, `sprout_math`, `sprout_jobs`, `sprout_ecs`, `sprout_schedule`, `sprout_app`, `sprout_reflect`, `sprout_commands`, `sprout_scene`, `sprout_input`, `sprout_window`
- **Rendering & Media:** `sprout_render`, `sprout_render2d`, `sprout_render3d`, `sprout_render_advanced`, `sprout_shader_graph`, `sprout_vfx`, `sprout_audio`, `sprout_acoustics`, `sprout_ui`, `sprout_accessibility`
- **Physics, Animation, AI & World:** `sprout_physics` (native Jolt 2D and 3D), `sprout_physics3d` (portable preview), `sprout_animation`, `sprout_ragdoll`, `sprout_nav`, `sprout_ai`, `sprout_vehicles`, `sprout_characters`, `sprout_world_sim`
- **Assets, Streaming & Networking:** `sprout_assets`, `sprout_asset_import`, `sprout_asset_io`, `sprout_asset_watch`, `sprout_asset_stream`, `sprout_streaming`, `sprout_net`, `sprout_script`, `sprout_script_host`, `sprout_script_abi`
- **Authoring, Editor, CLI & Live Ops:** `sprout_editor`, `sprout_editor3d`, `sprout_editor_play`, `sprout_editor_desktop`, `sprout_level2d`, `sprout_remote`, `sprout_sequencer`, `sprout_procgen`, `sprout_devtools`, `sprout_diagnostics`, `sprout_l10n`, `sprout_patching`, `sprout_build_cache`, `sprout_playtest`, `sprout_templates`, `cli` (`sprout`)
- **Samples & E2E Verification:** `games/pong`, `games/pong-desktop`, `games/platformer`, `games/platformer-desktop`, `games/sprites-demo`, `games/mesh-demo`, `games/physics3d-demo`, `games/script-demo`, `games/animation-bench`, `games/agent-e2e` (headless agent & newcomer E2E verifier)
