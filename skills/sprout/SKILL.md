---
name: sprout
description: Use Sprout's pinned Carrot toolchain and local CLI to scaffold a headless game, inspect a reflected command schema, edit and replay an authoring scene, and run tests.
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
   3 unimplemented import/export. Do not retry an unsupported feature as
   though it were available. Respect scene input limits listed in
   [sprout_commands](../../packages/commands/README.md).

The command workflow above is exercised by `scripts/check_cli.py`. GUI,
asset import, export, the remote API and game scene playback are later gates;
a CLI scaffold or state-edit test is not a proof of those systems.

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

## Remote JSON-RPC 2.0 & MCP (`sprout remote`)

Headless remote automation is implemented in `sprout_remote` and exposed via
`sprout remote`. It is **disabled by default**, loopback-only (`127.0.0.1`,
`localhost`, or `::1`), requires a bearer token of at least **16 bytes** on
every call (constant-time verified), bounds request size
(`--max-request-bytes`, default `262144`), and enforces path containment under
`--project-root`.

Pass a single JSON-RPC 2.0 / MCP request with `--request`, or omit `--request`
to send newline-delimited requests on stdin:

```sh
# Single request (returns JSON-RPC response on stdout)
sprout remote \
  --enable \
  --host 127.0.0.1 \
  --token "replace-with-random-token-16+" \
  --project-root "$PWD" \
  --world 0000000000000001 \
  --request '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{"auth_token":"replace-with-random-token-16+"}}'
```

Supported JSON-RPC methods include `schema.describe`, `scene.dispatch`,
`scene.snapshot`, `scene.entity`, `play.start`, `play.pause`, `play.stop`,
`play.step`, `input.inject`, `logs.read`, `profiler.snapshot`,
`screenshot.capture`, and `asset.validate_path`. Supported MCP methods are
`initialize`, `tools/list`, and `tools/call`. Every request requires
`params.auth_token`. See [sprout_remote](../../packages/remote/README.md) for
security defaults and error codes (`-32001` / `unauthorized` on invalid token).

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
- **Networking, tooling & delivery**: `sprout_remote`, `sprout_net`,
  `sprout_script_abi`, `sprout_diagnostics`, `sprout_playtest`,
  `sprout_build_cache`, `sprout_patching`, `sprout_templates`.
