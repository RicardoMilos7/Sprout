---
name: sprout
description: Use Sprout's pinned Carrot toolchain and local CLI to scaffold a headless game, inspect reflected command schemas, edit and replay scenes, cook explicit asset packs, export native or browser builds, and run tests.
---

# Sprout: agent quickstart

Read [ENGINE.md](../../ENGINE.md) and [docs/roadmap.md](../../docs/roadmap.md)
before promising features. This checkout has a headless authoring CLI and
runtime foundation, not a feature-complete game editor. Only use APIs
demonstrated by the source and tests at the current revision.

1. Set up the exact compiler per [docs/development.md](../../docs/development.md).
   Confirm its version, commit, and official package source.
2. Install the CLI from the repository root:

   ```sh
   carrot install --path cli --locked --no-modify-path
   # Use the installed bin from CARROT_HOME/bin on PATH.
   sprout --help
   ```

3. In a separate writable working directory, create a starter project; set
   `SPROUT_ROOT` to the absolute path of this trusted Sprout checkout.

   ```sh
   sprout create 0000000000000001 --project my_game --engine "$SPROUT_ROOT" --json
   cd my_game
   sprout build --json
   sprout run
   # Sprout: 2 fixed steps
   sprout test --json
   ```

   The scaffold creates a new single-name directory, a Carrot project with a
   public core example/test, and a separate empty authoring scene. It refuses
   an existing directory and never overwrites existing files. The generated
   runtime does not yet load/render the scene. The explicit local build,
   run, and test commands invoke the trusted Carrot on PATH in that directory.

4. Discover available scene edit methods and the exact reflected parameters:

   ```sh
   sprout query commands --json
   sprout query schema create_entity --json
   sprout query scene --json < scene.json
   ```

5. Edit through the same shared commands the future editor will call. In a
   POSIX shell, submit method and JSON parameter pairs; write to a **different**
   output file so your shell doesn't truncate the input.

   ```sh
   sprout edit --json \
     create_entity '{"id":"0000000000000001","name":"Root","parent":null,"position":{"x":0,"y":0,"z":0}}' \
     create_entity '{"id":"0000000000000002","name":"Player","parent":"0000000000000001","position":{"x":3,"y":2,"z":0}}' \
     rename_entity '{"id":"0000000000000002","name":"Fern"}' \
     undo '{}' redo '{}' \
     < scene.json > edited.json
   sprout query scene --json < edited.json
   ```

   A successful batch outputs the complete canonical snapshot. A failed
   batch outputs no partial scene. With `--json`, errors use `code`,
   `location`, `message`, and `suggestion`; always check the exit code
   before accepting an output file. Journal history lives within a session
   or batch; it is not saved with the scene. IDs are nonzero lowercase hex
   strings of 16 digits (one world namespace and an object ID), not floats
   or runtime slots.

   For portability, pass arguments as an array to a subprocess runner rather
   than assembling a shell command string. For JSON compiler responses use
   `--json`: the child retains stderr and suppresses stdout, returning a
   status object. Without it, child output is inherited.

6. Current exits: 0 success, 1 scene/IO/compiler failure, 2 usage error,
   3 unsupported feature or target. Do not retry an unsupported feature as
   though it were available. Respect scene input limits listed in
   [sprout_commands](../../packages/commands/README.md).

The command workflow above is exercised by `scripts/check_cli.py`. A CLI
scaffold or state-edit test is not a proof of all renderer, GUI, deployment,
or game-scene playback capabilities. Check the corresponding runtime tests.

## Cook asset packs and export existing games

From the engine checkout, the original game projects provide these tested
examples (the output name must not already exist in its project root):

```sh
sprout import --json --project-root games/pong-desktop \
  --output court.spk src/art/court.srg
sprout export desktop --project-root games/pong --output pong-release.zip
sprout export web --project-root games/sprites-web \
  --file verify.mjs --output web-release.zip
```

`import` requires explicit project-relative assets with existing adjacent
`.sproutmeta` sidecars and their full dependency closure; it cooks and verifies
a real SPK1 pack. `export` builds the existing project using the trusted
pinned compiler, locked/offline release options, and validates a ZIP with
entry checksums. Desktop uses the current supported host. Web uses the game's
own `index.html`, generated `sprout.mjs`/`sprout.wasm`, and explicit `--file`
resources; choose verified existing packs with repeatable `--asset-pack`.
Both commands refuse overwrites and out-of-root files. Android/iOS and
cross-desktop SDK export remain unsupported. See [the CLI guide](../../cli/README.md)
for exact path/size limits and the independent execution tests, not just
archive creation. Never include a credential as an exported resource.

## Versioned component workflow (implemented)

The current authoring scene supports one concrete registered `sprout.Actor`
record per entity. To derive its exact type ID from the running CLI and edit
it without handwritten identifiers, use a subprocess argument array. From
the project created above (after producing `edited.json`), this Python
example invokes the Carrot CLI only; Python is not part of the engine:

```python
import json
import subprocess
from pathlib import Path

def call(*args, scene=None):
    proc = subprocess.run(["sprout", *args, "--json"], input=scene,
                          capture_output=True, check=True)
    return proc.stdout

schema = json.loads(call("query", "component-schema", "sprout.Actor"))
address = {"id": "0000000000000002", "component": schema["name"],
           "type_id": schema["id"]}
actor = {"health": 100, "enabled": True, "label": "Fern", "tags": ["plant"]}
snapshot = call(
    "edit", "add_component", json.dumps({"address": address, "value": actor}),
    "set_property", json.dumps({"address": address, "path": "/health",
                               "value_json": "75"}),
    "undo", "{}", "redo", "{}", scene=Path("edited.json").read_bytes(),
)
assert json.loads(call(
    "query", "component", address["id"], "--component", address["component"],
    "--type-id", address["type_id"], "--path", "/health", scene=snapshot,
)) == 75
Path("with_actor.json").write_bytes(snapshot)
```

The snapshot stores an actual nested record with type ID, name, version and
typed fields. Older version-1 scenes and compatible version-1 Actor records
migrate on load; malformed or future records are rejected. `value_json`
contains the JSON text of exactly one replacement value. Property paths are
RFC 6901 relative to the value; they can never access the envelope or a file.
Component edits, create/delete and undo/redo share a single journal and
validation path.

Authoring documents accept up to **16,384 entities** and **8 MiB** of JSON.
These are shared scene limits, not limits on a smaller transport page or the
runtime ECS. Each individual command JSON is bounded to 4 KiB.

## Game code

A complete playable project can also be created from a [Hub starter](../../docs/guide/README.md): `sprout game new NAME --starter platformer --engine ROOT`. Other IDs are `top-down`, `third-person` and `empty`. The ordinary game run, test and export commands apply to the generated project.

`sprout game new NAME --engine ROOT --json` creates a game package and a
`scene.sprout.json` that uses it. Write `#[component]`, `#[resource]` and `#[event]`
structs and `#[system]` functions in any file of `src/`; `src/lib.ct` is generated from
them, so never edit it. Then:

```sh
sprout game list NAME --json   # components, resources, events and systems
sprout game run NAME --frames 120 --stick 1,0 --json
carrot test NAME
```

`run --json` prints one object per line: `log`, `reload`, and a final `end` with
every body and resource. Exit 1 means the build failed or the game could not run.
Give an entity a component with
`sprout edit set_game_component '{"id":"0000000000000001","name":"Mover","settings":[{"name":"speed","value":"5"}]}'`;
`"settings":null` takes it away. `set_resource` and `set_system` do the same for the start
values of resources and for turning systems off. The API is in
[sprout_game](../../packages/game/README.md).

## Remote JSON-RPC 2.0 & MCP (`sprout remote`)

Headless remote automation is implemented in `sprout_remote` and exposed via
`sprout remote`. It is **disabled by default** and runs over private stdin/stdout;
it opens no network listener by default. Explicit `--enable --listen --port N` permits one
authenticated loopback-only RPC client with bounded deadlines. It does not expose
MCP over TCP or accept wildcard/remote addresses. The trusted launcher sets `SPROUT_REMOTE_TOKEN`
to a random 16–128 byte secret. Never put credentials in argv, version control,
logs or model prompts.

```sh
# Launch from a private parent process with SPROUT_REMOTE_TOKEN already set.
sprout remote --enable --project-root "$PWD"
```

Send bounded newline-delimited UTF-8 JSON requests with a fresh non-null
`id`; the process responds immediately. Raw requests supply
`params.auth_token` from the parent's secret store. For `--mcp-stdio`
the trusted launch environment also sets the matching
`SPROUT_REMOTE_CLIENT_TOKEN`; initialize the connection before listing or calling
tools. Credentials and request payloads are not command-line flags.

Supported RPCs include `schema.describe`, `scene.dispatch`, `scene.snapshot`,
`scene.entity`, and the documented play/diagnostic methods. See
[sprout_remote](../../packages/remote/README.md) for wire examples, exact
bounds, security behavior, and whether a tool performs a real operation or
returns a deterministic receipt.

To build a level without a screen, the owner starts the server with
`--allow-write`, and `--world` with the scene's world ID. Then:

1. Send the tile picture with `asset.write` (`base64`), or use one that
   `asset.list` shows.
2. Build the scene with `scene.dispatch`: `create_entity`, `set_position`,
   `set_visual`, and `set_node` with a `TileMap` whose `texture` is the picture.
   For an existing scene, `asset.read` it and pass its text to `scene.load`.
3. Make the level with `level.new`, name its tiles with `define_tile`, and paint
   with `brush`, `flood` and `stamp`; `undo` takes a step back. `put_layer` and
   `drop_layer` change layers, and `set_layout` guides, lights and walls.
4. Write both with `scene.save` and `level.save`. Pass `replaces` for a file that
   exists.

`packages/remote/tests/check_level_paths.py` is a complete example, and gives
the same files as the same steps in Studio.

To try the project's real game without a screen, the owner starts the server
with `--allow-game`. Then call `game.start` with `{"scene":"scene.sprout.json",
"wait_ms":60000}`, `game.step` with frames and input, `game.inspect` for the
world, `game.logs` for messages and `game.picture` for a PNG. Edit the sources
while it runs; the new code is swapped in. Equal steps after `game.restart`
give equal games, so a fix can be compared with what was before it.

## Engine Packages

In addition to the authoring CLI foundation, the workspace includes modular
Carrot packages under `packages/` (check each package's `README.md` and tests
for its exact public API before using it):

- **World & streaming**: `sprout_streaming` (sector-relative coordinates,
  predictive cell streaming, residency budgets, SSE LOD), `sprout_asset_stream`
  (non-blocking prioritized background queues with dependency DAG ordering,
  SHA-256 verification, proxy fallback, and per-frame upload budgets),
  `sprout_world_sim`, `sprout_procgen`.
- **Rendering, VFX & characters**: `sprout_render`, `sprout_render2d`,
  `sprout_render3d`, `sprout_render_advanced`, `sprout_vfx`,
  `sprout_characters`, `sprout_animation`, `sprout_sequencer`.
- **Physics, navigation & AI**: `sprout_physics`, `sprout_physics3d`,
  `sprout_ragdoll`, `sprout_vehicles`, `sprout_nav`, `sprout_ai`.
- **Audio, UI, accessibility & localization**: `sprout_audio`,
  `sprout_acoustics`, `sprout_ui`, `sprout_accessibility`, `sprout_l10n`.
- **Networking, tooling & delivery**: `sprout_remote`, `sprout_net`
  (server, prediction, snapshots, RPCs; no I/O), `sprout_net_link` (UDP and
  WebSocket connections for it; see `games/net-demo`),
  `sprout_script_abi`, `sprout_diagnostics`, `sprout_playtest`,
  `sprout_build_cache`, `sprout_patching`, `sprout_templates`.

### Scripted schedules and hot reload

See [the public game API](../../packages/game/README.md) for enum states, fixed
simulation, ordered groups, run conditions and grouped parameters. Use the
generated `sprout_conditions` module for checked predicate keys. A
`Local<T>` belongs to the named system and survives runtime replacement;
authored scene fields and opt-in player saves are separate. A runtime resource
that can be absent should use `#[resource(optional: true)]` and
`Option<Res<T>>` in consumers. Verify an actual two-image swap, not only
snapshot serialization, with the pinned compiler on PATH:

```sh
carrot test packages/game --locked --offline
carrot test packages/script_host --locked --offline
carrot run packages/script_host --example state_reload --locked --offline -- games/script-demo
```
