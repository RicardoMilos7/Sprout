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

Export remains unsupported until the next verified packaging checkpoint.

The registered component example `sprout.Actor` has a real versioned type
descriptor. Use `sprout query component-schema sprout.Actor --json` to get its
exact ID, then `sprout query component ENTITY --component sprout.Actor
--type-id ID --path /health --json < scene.json` to query an attached value.
The agent quickstart includes the corresponding add and edit operations.

Authoring documents accept up to **16,384 entities** and **8 MiB** of JSON.
These are shared scene limits, not limits on a smaller transport page or the
runtime ECS. Each individual command JSON is bounded to 4 KiB.
