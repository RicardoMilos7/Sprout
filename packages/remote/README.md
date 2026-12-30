# `sprout_remote`

Authenticated headless JSON-RPC 2.0 and private MCP stdio tools over
`sprout_commands`. Disabled by default: private stdin/stdout is the default
transport. An explicit `--enable --listen` starts a single-client numeric
loopback-only TCP listener for raw authenticated JSON-RPC. No HTTP, public
interface, remote MCP or implicit network service is provided.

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

The formerly documented `--token` and `--request` flags are rejected:
argv is neither a private credential store nor a safe interactive transport.
A nonzero port is valid only with explicit `--listen`. Startup and transport
errors go to stderr, not MCP stdout. MCP tool execution errors return
`isError: true` with the structured diagnostic in their text content.

## Explicit local socket

    sprout remote --enable --listen --host 127.0.0.1 --port 0 --project-root /absolute/project/path

Supply the same owner-issued `SPROUT_REMOTE_TOKEN` in the environment.
Only literal 127.0.0.1, ::1, or localhost (mapped to 127.0.0.1 without DNS)
are admitted. The process prints its actual numeric bound endpoint to
stderr, accepts exactly one loopback peer, closes the listening socket,
and processes LF-delimited raw JSON-RPC. Every request needs a matching
`params.auth_token`; MCP is deliberately disabled on the socket. Native
cooperative waits enforce a 30-second accept budget, 15-second read idle
timeout, 5-second write timeout and ten-minute session lifetime, in
addition to the shared frame/request/rate limits. This is a private
localhost control channel, not TLS, and must not be forwarded or exposed
via a proxy; use stdio if other local users should not access the port.
Each fresh CLI session starts with a fresh document. Run the native check:

    python3 packages/remote/tests/check_loopback.py /path/to/sprout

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
- No command execution or script eval tool is exposed, and no file outside the
  project is read or written. The owner decides at the start about two more
  things: `--allow-write` lets a client change files of the project, and
  `--allow-game` lets it run the project's game code. With both, a client can run
  any code as you. Zero unsafe code in the remote package.

After building/installing the CLI, run the real subprocess regression:

    python3 packages/remote/tests/check_stdio.py /path/to/sprout

The harness generates a fresh token, tests responses before EOF, exercises
both protocols, rejects unauthorized and duplicate requests and confirms
that project sentinel files are untouched.

### Real document and replay workflows

- `scene.load` takes a complete snapshot string and replaces only the current
  world's edit document after validation. It rejects Play states or another
  world namespace; history is reset only by a successful load.
- `scene.schema` has the exact reflected command metadata and corresponding
  JSON Schema. `scene.component` reads a registered component using durable
  entity ID, component name, type ID, and optional JSON Pointer.
- `scene.runtime_snapshot` constructs a real ECS world from the active document
  (including hierarchy and supported typed components), then captures its
  authored projection. It is not a serialization of arbitrary live processes.
- `level.new`, `level.load`, `level.snapshot`, `level.schema`, and
  `level.dispatch` connect directly to `sprout_level2d.LevelSession`.
  The level is separate from the ECS scene. Grid and atlas are explicit typed
  objects; all edits, placement, terrain rules, flood fill and history use the
  shared implementation, not a second editor. Remote levels admit up to
  64×64 cells, eight layers and 128 undo entries; this is a transport-specific
  budget, not the larger local authoring limit.
- `editor3d.demo_replay` executes the real fixed courtyard replay using
  authored-scene reloading, character controller and render queue culling;
  returns replay checksum, position, grounded/wall ticks and visible draws.
  It does not execute user scripts, accept arbitrary games or create screenshots.

### 3D authoring over the same private agent transport

`editor3d.new` creates a bounded terrain and object session;
`editor3d.load` transactionally imports the canonical `Editor3dSession` scene,
and `editor3d.snapshot` returns the canonical string and journal counters.
`editor3d.schema` exposes the reflected records for the exact shared
operations `spawn`, `delete`, `transform`, `material`, `terrain_brush`,
`debug_view`, `undo`, and `redo`, executed with `editor3d.dispatch`.

For example, the transform arguments are
`{"method":"transform","params":{"id":"0000000000000001","position":[1,2,3],"half_extents":[1,1,1],"yaw_deg":15}}`.
Object IDs in commands are nonzero lowercase 16-hex strings, preserving
the entire u64 range without JavaScript number rounding. Keep the
canonical snapshot as a string when passing it back through JSON-RPC:
the engine's 3D file format contains exact decimal u64 object IDs.

Vectors use exactly three finite coordinates; PBR color records are checked
for their required 3/4 channels and legal values. Remote 3D sessions are
bounded to 128 objects, 64×64 terrain samples, and 128 history entries.
All command application is transactional against a validated candidate;
rejected data leaves both canonical state and its journal untouched.
This surface authors data and executes built-in replay, not an arbitrary
live graphics editor or remote system command.

### Project files

| Method | What it does |
| --- | --- |
| `asset.list` | Files of the project, or below `folder`, with their sizes; up to 2,000. |
| `asset.read` | One file of up to 512 KiB, as `text` or `base64`, with its `sha256`. |
| `asset.write` | Makes a file from `text` or `base64`. To replace one, pass the `sha256` you know it by as `replaces`. |
| `scene.save` | Writes the edit document to `path`, usually `scene.sprout.json`. |
| `level.save` | Writes the tile level to `path`, usually `level.sprout.json`. |

- The three that write need a server started with `--allow-write`.
- A file somebody else changed is not overwritten (`file_changed`), and readers
  see the old file or the new one, never a part.
- Paths are checked by name and by the folder they really are in: `..`, absolute
  paths, links and junctions are refused, and so are hidden files and `target`.

This check builds a level and its scene and compares the files with those that
Studio's panes, pointer and keys make from the same steps:

    python3 packages/remote/tests/check_level_paths.py /path/to/sprout

### The project's real game

`game.*` plays the project's own game: its components and systems, built as
Studio builds them. Game code has every right of your account, so this is off
until the server's owner adds `--allow-game`; without it every `game.*` call is
refused with `game_not_allowed` and nothing is built.

    sprout remote --enable --allow-game --project-root /absolute/project/path

| Method | What it does |
| --- | --- |
| `game.start` | Builds and opens the game, paused at frame 0. It plays the edit document, or the scene file `scene` of the project. |
| `game.status` | `Building`, `Paused` or `Failed` with the reason, the frame and the object count. |
| `game.step` | Simulates `frames` (1–240) of 1/60 second with the axes `x` and `y`, the actions in `held` and the buttons in `press`: the name of one in the scene, or `screen/key` for an element of an open [screen](../../docs/game-screens.md). `game.inspect` lists those. |
| `game.restart` | Begins again from the first frame. |
| `game.inspect` | Lists objects, 32 at a time or only those with `component`, with resources, states and events; with `object`, all its components. |
| `game.set`, `game.system` | Change a field, or switch a system, until the next restart. |
| `game.logs` | Log lines, build messages and printed text from line `after` on. |
| `game.profiler` | Measured times of the steps and of each system. |
| `game.picture` | The current frame as PNG, up to 1280×1280, drawn as an exported game draws it, with its screen controls. |
| `game.stop` | Ends the game. |

- `game.start`, `game.status`, `game.restart` and `game.logs` take `wait_ms`, up
  to 300,000, to wait for a build or a new line. Prefer it to asking repeatedly:
  a session has 4,096 requests.
- The game stands still between orders. Equal steps from a restart give equal
  games, except where the code itself asks the clock or the system.
- It runs in a process of its own: a crash, an endless loop or printed text does
  not touch the session or the protocol. A crash is answered with `game_ended`
  and its message; the edit document stays. The game does not inherit the
  session's credentials.
- A changed source file is built and swapped into the running game; `game.logs`
  says when, or shows the compiler's message while the old code goes on.
- Object IDs are 16 hex digits, also those of objects made while playing.

This check plays two demos: refusals, equal replays, inspection, pictures, a hot
reload, a crash and MCP. It needs `carrot` on PATH and a GPU device:

    python3 packages/remote/tests/check_live_game.py /path/to/sprout

### Actual sample Play simulation

The separate `preview.*` family executes the **same fixed-step ECS preview**
used by the editor's isolated subprocess (remote mode materializes the
world directly in the private control process). `preview.start` takes the
current canonical edit document; `preview.input` supplies finite normalized
move axes; `preview.step` advances 1–240 actual 60 Hz simulation ticks and
returns measured step execution nanoseconds. `preview.control` pauses or
resumes; an explicit step works in either state. `preview.status` reports
the active position/frame; `preview.snapshot` captures the real mutated ECS
authored projection; `preview.stop` discards it. A new start from the
unchanged edit scene resets the motion. This uses the documented sample
movement system (first enabled Actor, otherwise first authored entity),
not arbitrary project gameplay. The legacy `play.*` authoring-clock API
remains for existing scripted playtest adapters.

### Actual offscreen preview PNG

`scene.preview_image` is separate from the legacy scene-hash receipt. It is
an explicit, bounded GPU capture using `sprout_render2d`'s real camera,
sprite drawing and texture readback. The projected authored positions
are six-pixel opaque markers; enabled Actors are gold, disabled Actors
gray and other entities mint. It is an inspection view of an active
scene, not an arbitrary live game's swapchain, shader pipeline or 3D
framebuffer. No file is written.

Use `{"source":"edit","width":128,"height":128}`; optional source
`active` selects isolated legacy authoring Play state, `preview` selects
the actual sample ECS runtime. The optional world extents default to the
pixel dimensions and origins to 0; sizes are bounded to 256×256, up to 2,048
entities, sixteen explicit attempts per private session and a 512 KiB
PNG cap (base64 plus JSON fits the 1 MiB transport response limit).
Raw JSON-RPC returns PNG base64, dimensions, actual drawn marker count,
adapter name and software-provider flag. Private MCP returns standard
`image/png` image content. A missing dynamic GPU provider or adapter is an
explicit `gpu_unavailable` error, not a fabricated pixel receipt; ordinary
headless scene, level, replay and preview simulation commands remain
available.

With the same native GPU provider environment used for the renderer
oracles, run:

    python3 packages/remote/tests/check_preview_image.py /path/to/sprout

This subprocess regression decodes PNG pixels independently, checks exact
background/marker colors and clipping, then measures movement through the
actual ECS preview and verifies unchanged edit pixels. It also checks
standard MCP image content and a deliberately unavailable provider.

### Reproduce preview sessions with actual receipts and measurements

`preview.logs` returns the last 1,024 accepted simulation commands and
resulting frame/position records, plus the last 32 actual runtime rejection
diagnostics (transport-level invalid parameters are separately reported
as JSON-RPC errors). `preview.profiler` reports measured step call durations
in monotonic-clock nanoseconds, stepped frames, accepted/rejected commands
and dropped events. No timings are included in deterministic replay receipts.

`preview.receipt` returns a canonical JSON string comprising the initial
and final authored scene checksums, final mode/frame, and ordered action/
result records. `preview.replay` accepts this exact string, materializes a
fresh ECS world from the current edit scene and uses the same fixed-step
command kernel. Every frame/mode/position transition and the final checksum
must match before it replaces the previous isolated preview. Tampered
events, wrong initial scenes and truncated journals reject without
touching the current run. If a long preview wraps its bounded event ring,
it continues simulating and logs remain useful, but `dropped_events > 0`
explicitly means that receipt is not a complete replay from startup.
Checksums are deterministic FNV-1a receipts, not cryptographic signatures.
Stopping a preview drops its real world and retains just the bounded
receipt, profile and diagnostics for later inspection.
