# `sprout_remote`

Authenticated headless JSON-RPC 2.0 and private MCP stdio tools over
`sprout_commands`. Disabled by default: neither this package nor
`sprout remote` opens a TCP/HTTP listener. Loopback settings are validated
but are metadata only.

## Interactive transport

Launch the installed Sprout executable with:

    sprout remote --enable --project-root /absolute/project/path

Set `SPROUT_REMOTE_TOKEN` to an independently generated owner credential
(16–128 bytes) in the private launch environment, not the command line.
Send one bounded UTF-8 JSON object followed by LF. The process replies and
flushes immediately, without waiting for EOF. Each raw request supplies
`params.auth_token`. For example, a trusted client constructs a request
object with `jsonrpc: "2.0"`, a fresh request `id`, `method:
"scene.snapshot"`, and an `auth_token` in `params` from its secret store.

For an MCP stdio client, append `--mcp-stdio` and configure the trusted
launch to supply both `SPROUT_REMOTE_TOKEN` (server policy) and the matching
`SPROUT_REMOTE_CLIENT_TOKEN` (client credential) privately. The parent
process owns the pipes. Do not copy those variables into tool arguments,
model prompts, logs or version control. The MCP client sends `initialize`
and `notifications/initialized`, then `tools/list` and `tools/call`. This
adapter supports the 2024-11-05 MCP wire version. It is not a network
server, and does not promise newer MCP protocol revisions.

The formerly documented `--token`, `--request` and nonzero `--port` flags
are rejected: argv is neither a private credential store nor a safe
interactive transport. Startup and transport errors go to stderr, not
MCP stdout.

## Bounds and capabilities

- At most 1 MiB per inbound frame (256 KiB by default), strict UTF-8/JSON,
  bounded parse depth/nodes, unique IDs, 4,096 frames per transport session,
  128 frames per one-second window, and a 1 MiB response cap.
- Notifications do not perform authoring mutations; only non-null
  request IDs receive responses. Invalid, duplicate or incomplete frames
  never execute commands.
- `asset.validate_path` performs **lexical** portable path validation only:
  rejects traversal, absolute paths, control characters, Windows device
  names, trailing dot/space and alternate-stream syntax. No file is opened
  or resolved; symlink, junction and mount containment are not guaranteed.
- `scene.dispatch` uses the real shared typed authoring commands and
  undo/redo; `scene.snapshot` returns the canonical scene.
- Play mode clones the edit scene, isolates edits, counts bounded frame
  steps and records input. It does not by itself run a game loop.
  `screenshot.capture` is a legacy **scene-hash receipt**, not rendered
  pixels; `profiler.snapshot` reports deterministic counters, not timings.
- No arbitrary command execution, filesystem read/write or script eval
  tool is exposed. Zero unsafe code in the remote package.

After building/installing the CLI, run the real subprocess regression:

    python3 packages/remote/tests/check_stdio.py /path/to/sprout

The harness generates a fresh token, tests responses before EOF, exercises
both protocols, rejects unauthorized and duplicate requests and confirms
that project sentinel files are untouched.
