# sprout

Install with the [pinned toolchain](../docs/development.md):

```sh
carrot install --path cli --locked --no-modify-path
```

Put the resulting Carrot installation's `bin` on PATH. The CLI uses the
official `args` package for argument parsing/help. All scene edits call
`sprout_commands`; no shell or file paths are accepted by the shared command
layer.

See the [agent quickstart](../skills/sprout/SKILL.md) for a runnable scaffold,
build/run/test and scene-authoring walkthrough. `sprout create WORLD` alone
writes an empty scene to stdout; with `--project NAME --engine ROOT` it
creates a fresh starter project and checks it with the local compiler offline.
Explicit local scaffold, asset import and release export operations write files; scene JSON commands do not.

`sprout edit METHOD PARAMS_JSON ...` reads one scene from stdin, performs up to
256 edits in a private session, and returns a canonical scene only if every
command succeeds. Undo and redo apply inside that session. To persist, validate
the exit code before replacing the old snapshot. Never redirect output back to
the input file; ordinary shells truncate it before Sprout starts.

`sprout query commands`, `query schema METHOD`, `query components`,
`query component-schema NAME`, and `query scene` discover
and validate the current headless scene API. Errors are structured with
`--json`. Explicit local `build`, `run` and `test` call the installed
Carrot in the current project with fixed arguments and optional `--release`.
Machine mode emits one JSON status object and suppresses child stdout; compiler
stderr remains visible. The runtime doesn't require CLI code.

The scaffold's `scene.json` is separate from the headless runnable core
example; it is not a rendered game yet.

## Write and run a game

```sh
sprout game new my_game --engine path/to/Sprout
sprout game list my_game
sprout game run my_game --stick 1,0 --frames 120
sprout game run my_game --watch
```

`new` creates a [game package](../packages/game/README.md) with a scene.
`list` builds it and prints its components, resources, events and systems. `run` plays
`scene.sprout.json`, or `--scene FILE`, without a window: `--stick X,Y` and repeatable
`--hold ACTION` set the controls and `--seed` the random sequence. `--watch`
plays in real time and swaps in the code when it changes. `glue` only writes the
`src/lib.ct` that joins the marked items; the other commands do it by themselves. The exit
status is 1 if the game could not run. With `--json` every log line, reload
and the final state is one JSON object per line.

Give entities components with the `set_game_component` scene command, set what a
resource starts with with `set_resource`, and switch systems with `set_system`. `run`
executes the package's native code, so only run packages you trust.

## Import a shipping asset pack

```sh
sprout import --json --project-root games/pong-desktop \
  --output court.spk src/art/court.srg
```

The required project root contains `carrot.toml`; every source filename is
explicit and project-relative. Each must have an adjacent `.sproutmeta`
containing its stable UUID, kind, source credit and license. Supply the entire
dependency closure, in any order. Real image, WAV and embedded static GLB
adapters, pre-cooked runtime records, text/shader/bytes, scenes and prefabs use
the same Sprout asset registry. To cook an authored component scene explicitly,
add a repeatable `--authoring scene.json` with a `text` sidecar. The tool does not
guess a license/identity, scan directories, follow glTF external URIs, change
source files or rewrite sidecars.

It validates the batch, builds the canonical SHA-checked SPK1 pack and
independently reopens/mounts it. The JSON receipt reports the pack's SHA-256,
size, ordered stable IDs, decoded count and resident payload bytes. Publish
uses a synced, unique sibling file and an atomic no-replace hard link:
`--output` must be a fresh portable root-level `.spk` filename. Existing
files, directories and symlink aliases cannot be overwritten. Filesystems
without same-directory hard links fail closed. Path containment checks both
portable lexical names and actual canonical regular files (including
sidecars), not merely string prefixes. This is a trusted **local** project
tool, not a race-proof filesystem sandbox against another malicious process
renaming project directories concurrently. If staging cleanup fails the
receipt identifies the temporary name. All input/batch limits are inherited
from the actual bounded asset importer.

Run the real subprocess fixture:

```sh
python3 cli/tests/check_import.py target/carrot/debug/bin/sprout
```

## Export a runnable desktop release or browser site

```sh
sprout export desktop --project-root games/pong --output pong-release.zip
sprout export web --project-root games/sprites-web --file verify.mjs --output web-release.zip
```

The supported native desktop target is the **current supported host** (Linux,
Windows, Apple Silicon macOS). For a package with several binary targets,
select `--bin NAME`. The browser target is `web` or `wasm32-browser`; it requires
the game's own root `index.html`. Build the host to load the generated
`sprout.mjs` and `sprout.wasm` in the same directory, as the real sprite sample
does. This tool deliberately does not invent a generic asynchronous WebGPU
host or rewrite the game's HTML. Include each required host script, stylesheet,
image or other resource with repeatable `--file PROJECT_RELATIVE_PATH`.
Use repeatable `--asset-pack PROJECT_RELATIVE_SPK` for explicitly selected,
integrity/graph-validated shipping packs created by `sprout import`. Their
project-relative names are preserved. No project tree, hidden files or
credentials are automatically copied. The desktop entry is `sprout-app`
(`sprout-app.exe` on Windows); extract the ZIP and run it using the platform
runtime/provider dependencies required by your actual game. Dynamic GPU or
other native providers are **not** silently bundled; explicitly include
the permitted local resources your application needs.

The explicit trusted local compiler runs the pinned release build in a
fresh project-local staging directory, using `--locked --offline` and bounded
compiler parallelism. Packaging verifies the actual native executable or
browser Wasm signature and generated module, sorts portable ZIP entries,
preserves native executable permission bits and includes
`sprout-export.json` with target, entry point and per-file SHA-256. The
archive is reopened and every file digest and permission is checked before
atomic no-replace publication to the requested fresh root-level ZIP. ZIP
timestamps are normalized; independent compiler builds are not claimed
byte-identical. Input resources are bounded (32 MiB/file and 64 MiB total,
64 files), canonical ordinary project files only, and the same trusted-local
path/atomic publication contract as import applies. No arbitrary shell
commands, remote execution, project signing, notarization, app-store
distribution, mobile or cross-desktop SDK setup are implied. Android/iOS
export remains explicitly unsupported while engine platform gates are open.

Extract the browser release and serve its directory over a local HTTP server;
WebGPU requires a suitable browser/secure context and adapter. Verify actual
native execution and the original browser export with:

```sh
python3 cli/tests/check_export.py target/carrot/debug/bin/sprout --chromium /path/to/chrome-headless-shell
```

Omit `--chromium` only for an explicitly compile/package-only browser check.
The browser option runs the exported Wasm, generated JS glue and packaged host
module through the real project's pixel/presentation oracle; it is not a
mock-render test.

The registered component example `sprout.Actor` has a real versioned type
descriptor. Use `sprout query component-schema sprout.Actor --json` to get its
exact ID, then `sprout query component ENTITY --component sprout.Actor
--type-id ID --path /health --json < scene.json` to query an attached value.
The agent quickstart includes the corresponding add and edit operations.

Authoring documents accept up to **16,384 entities** and **8 MiB** of JSON.
These are shared scene limits, not limits on a smaller transport page or the
runtime ECS. Each individual command JSON is bounded to 4 KiB.
