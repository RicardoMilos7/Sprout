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
Only that explicit local scaffold creates files.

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

Native desktop authoring only for now. `import` and `export` deliberately
return exit status 3 and an unsupported diagnostic until their respective
asset/export systems land. The scaffold's `scene.json` is separate from the
headless runnable core example; it is not a rendered game yet.

The registered component example `sprout.Actor` has a real versioned type
descriptor. Use `sprout query component-schema sprout.Actor --json` to get its
exact ID, then `sprout query component ENTITY --component sprout.Actor
--type-id ID --path /health --json < scene.json` to query an attached value.
The agent quickstart includes the corresponding add and edit operations.

Authoring documents accept up to **16,384 entities** and **8 MiB** of JSON.
These are shared scene limits, not limits on a smaller transport page or the
runtime ECS. Each individual command JSON is bounded to 4 KiB.
