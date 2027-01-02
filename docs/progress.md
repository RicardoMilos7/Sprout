# Sprout development progress

The roadmap and acceptance gates are in [ENGINE.md](../ENGINE.md). Start each session by checking [blocked work](blocked.md) and the [friction log](friction-log.md). Only tested features count as implemented; a closed issue is not a substitute for its gate.

## January 1 - Screen designer (#169)

Radeon RX 7800 XT (DX12), Release, Carrot `ad09f0d535b6`.

- A screen file links `{Hero.Health.hp}` (a component of the entity named `Hero`)
  and `{Crop.wheat.price}` (a data entry) as it did `{Purse.coins}`, and `Each`
  over a data type has a row for every entry. They update when the component or
  the data file changes. `packages/game` 212 passed.
- Studio offers those links, lists broken ones with their element, sets the
  columns of tables, charts, windows, tooltips, rich markup, anchors and the
  game's theme file. `editor/desktop` 268 passed, 1 ignored.
- `games/menu-demo` is a menu, a settings screen and a ledger in a window made
  with `sprout game edit-screen`. Its code opens the menu and applies the two
  settings; nothing else. A Player test clicks the ledger's column headers.
- `live_screen_refresh`: a saved screen reaches a paused native game in 152 ms,
  a piece in 216 ms; a bad file keeps the previous one.

```sh
carrot test games/menu-demo --release --locked
carrot test packages/player --release --locked "demo ledger"
carrot test editor/desktop --release --locked screen
carrot run packages/editor_play --example live_screen_refresh --release --locked -- packages/game
```

## January 1 - Lights of 2D scenes on the graphics card (#187)

Radeon RX 7800 XT (DX12), Release. `day_night_lamp` shows a room by day and by
night where a wall stops a lamp's light; `tile_depth` checks a tile map placed
between shapes by depth and by layer; `light_parity` compares the software
picture of the editor with the card over 3,072 pixels. `tile_depth` expected
232 where the falloff at the pixel's centre is 234, as the card draws it.
`light_parity` now allows one level for each of its two lamps: one channel of one
pixel differs by two, where both lamps fall near a half level. Tile walls on
square, diamond and hexagonal maps are covered by `packages/level2d` (15/15), a
system changing the base light by `packages/game`, and the scene view and map
pane by the mounted test in `editor/desktop`.

```sh
carrot run packages/player --example day_night_lamp --release --locked
carrot run packages/player --example tile_depth --release --locked
carrot run packages/player --example light_parity --release --locked
carrot test packages/level2d --release --locked
carrot test packages/game --release --locked "base light"
```

## January 1 - Graphics and physics checks on the reference PC (#177, #180, #186)

Carrot `ad09f0d535b6`, Release builds, native Jolt, Radeon RX 7800 XT (DX12).

- **#177 colliders and #180 animation:** `packages/game_physics` 16/16, with
  the convex hull of a mesh, 3D tiles and imported root motion moving a
  collision-aware `CharacterController` across a reload. `packages/physics`
  36/36, `packages/physics3d` 13/13, `packages/animation` 42/42 and
  `games/room-demo` 2/2.
- **#186 partial meshes:** changing 1 % of 200,000 triangles sends 288,000
  bytes instead of 28,800,000. Median of nine samples in each of two runs:
  40.6-41.3 ms of processor time before and 2.3 ms after; submitting the upload
  10.3 ms before and 0.04 ms after.
- **#186 cut-out shadows:** a shader that discards half a rectangle gives the
  same pixels as a rectangle that is really cut, in sun shadows, lamp shadows
  and contact shading, with and without packed depth (no pixel differs).
- **#186 numeric textures:** the residency and readback test passes on the
  graphics card.

```sh
carrot test packages/game_physics --release --locked
carrot test packages/player --release --locked --ignored "200000 triangle mesh" -v --timeout 0
carrot test packages/player --release --locked --include-ignored "numeric textures are single-resident"
SPROUT_SHADER_CUTOUT_ONLY=1 carrot run games/mesh-demo --release --locked
SPROUT_SHADER_CUTOUT_ONLY=1 SPROUT_TEST_PACKED_DEPTH=1 carrot run games/mesh-demo --release --locked
```

The player and physics commands need the graphics and Jolt libraries that
`CARROT_WGPU_LIBRARY` and the linker's search path name.

## January 1 - Reference PC timings (#146, #149, #164, #165, #189, #198)

Measured on the [reference PC](reference-hardware.md) with Carrot
`ad09f0d535b6`, Release builds, while a browser and a music player also ran
(about 18% CPU). Two budgets failed as first measured and were fixed here.

| Issue | Budget | Measured |
| --- | --- | --- |
| #146 charts, 20 lines × 4,800 months | 60 FPS (16.7 ms) | **Was 183 ms** a frame with new data. Now median 5.8 ms, worst 8.0 ms with new data in every frame; 2.7 ms to paint again unchanged. With the pointer on the chart, its tooltip and new data in every frame, while a game and a screen recorder ran: median 8.9–9.8 ms, p99 14–16 ms in two runs of three and 30 ms in the third |
| #149 10,000 objects | point 0.1 ms, box 1 ms | Prepared picture: point 0.8–1.1 µs (p99 2.3 µs), box 54–72 µs (p99 142 µs). The first query after the world or camera changes prepares for 9–12 ms; the owner takes the limit to be for a prepared picture (January 1, 2027) |
| #164 50,000 texts | load 500 ms | 46–57 ms; two languages of 50,000 each 93–104 ms |
| #165 300,000 entities | save costs under 16 ms | **Every tick cost 220 ms** with saves enabled and all rows changing. Now 1.26 ms, as without saves; asking for the save 2.1–2.6 ms; worst tick while it writes 2.7 ms |
| #189 a field of 10,000 entries in Studio | 0.3 s | 240–257 ms; undo 227 ms |
| #198 10 systems, 10,000 rows | measured | Unused and read-only `ResMut`: no comparisons, 3.3–3.5 µs a frame. One edit of tracked rows: 2 µs of comparison, against 7–8 ms comparing whole resources |

Repeat them with, from the root:

```sh
carrot test packages/player --release --locked --ignored "400 years of months" -v
carrot test packages/render3d --release --locked --ignored "screen selection index" -v
carrot test packages/player --release --locked --ignored "screen query 10000" -v
carrot test packages/l10n --release --locked --ignored "50,000 texts load" -v
carrot run packages/save_io --example busy_world --release --locked
carrot run packages/save_io --example campaign --release --locked -- 300000
carrot test editor/desktop --release --locked --ignored "10,000 entries" -v
carrot run packages/game --example resource_cost --release --locked
```

The chart benchmark needs `CARROT_WGPU_LIBRARY` to name the graphics library.

## December 31 - Game screen themes, menus, shortcuts, touch and pointer-free play (#145, #172-#175)

Focused automated tests were added or strengthened for these issues and the Studio
Input panel bug below was fixed. On the exact pinned toolchain `46770beb526b`, the full
Player suite passes 172 tests with 0 failed and 4 ignored, `packages/input` passes 21/21,
both Studio Input-panel tests and all other new `editor/desktop` tests pass, realm-demo
passes 2/2 and atlas-demo 1/1, and the `screen_skin` example passes at 1280x720 and
3840x2160 at 0.75 and 2.0 scale (36 atlas quads each) plus approved-mod reload.
Physical display, controller, touchscreen and screen-reader trials were not performed.

- **Themes (#145):** the mounted skin example now defines pressed/disabled state frames
  for button, check and choice, asserts missing icons use the visible pink checkerboard and
  log once, checks `check_accessibility` and control bounds at 720p/4K and 75/200% scale,
  and verifies pressed state sound cues from keyboard activation. Native skin tests cover
  blue-orange and purple-gold palettes, reduced motion and high contrast retaining
  typography.
- **Menus (#175):** tests now assert the submenu stays inside the picture, exposes the
  Menu role and open-expanded state to accessibility, closes exactly one level with
  Escape as well as Left/Right and controller buttons, and reports the choice control's
  expanded state while its answer list is open and closed.
- **Shortcuts (#174):** added Alt and Command chord parsing/label/matching tests, real
  Keys-window learning of combinations, Tab/Enter/Escape and Cancel, and plain-letter
  typing consumed by a focused field. Fixed Studio's Input panel to ignore usual
  shared-purpose controls (`left`/`move_x`, `pad_a`/`jump`) exactly as runtime shares do.
- **Touch (#173):** added native packet tests for long-pressing a table row menu and a
  tooltip-only control without selecting or dragging, and for moving a window by its
  title with a finger; scroll suppression and 14 px edge resize remain covered.
- **Without a pointer (#172):** added keyboard/controller bring-to-front test, live
  region "Drop allowed" announcement test, and full Stage playthroughs of realm-demo
  (tooltip, province menu, recruit/select, shortcut Armies, drop regiment, court, Keys)
  and atlas-demo (next/previous selected land, tooltip, menu hand-over, banner plant,
  tray give-up) using only keyboard/screen actions and drop events, never a pointer.

Verification commands for an exact-pin environment:

```sh
carrot test packages/player --locked -j1
carrot test packages/input --locked
carrot test editor/desktop --locked "Studio's Input panel distinguishes" "Studio's Input panel ignores"
carrot test games/realm-demo --locked
carrot test games/atlas-demo --locked
carrot run packages/player --example screen_skin --locked -O0 -j1
```

The full Player, Input, Studio Input-panel and `screen_skin` example results above were
recorded on the exact pin.

Physical display, controller, touchscreen and screen-reader procedures are in
[device qualification](device-qualification.md).

## December 31 - Partial-issue follow-up (#163, #164, #165, #169, #178, #179, #180, #186, #187, #192, #193)

Follow-up agents completed local implementation and focused test coverage for the
previously partial issues. Exact-pin native results recorded centrally:

- **#163 mods:** `packages/mods` 10/10, `packages/save_io` 12/12 and Player 185
  tests cover all six content kinds, dependency/error reporting, path/ZIP/size
  refusal, mod receipts and switching back safely.
- **#164 translation:** `packages/l10n` 15/15, `packages/export` 20/20, Player 185
  tests and the mounted Studio translations workspace test pass; declared language
  fonts validate and export bundles required fonts. The 50k-key timing remains a
  reference-PC gate.
- **#165 saves:** `packages/save_io` 12/12 covers compressed campaigns, opt-out
  field refusal, byte-limit refusal preserving old slots, atomic publish, metadata
  and browser-readable receipts; reference-PC save-submit timing remains open.
- **#169 screen designer:** `packages/screens` 30/30 and focused `editor/desktop`
  tests cover grid columns, typed resource/event bindings, reusable pieces with
  overrides/reset/update/error handling, language/size preview and mounted live
  edits; the gated shared-library live-refresh test and a combined authored demo
  remain open.
- **#178 glTF:** `packages/asset_import` 37/37, Player 185 tests and script tests
  9/9 cover sidecars, vertex colors, optional-extension notes, transforms/emissive/
  unlit, Meshopt/Draco/Basis guidance, SMH5 pass-through, unified read limits and
  the fuzz gate; long coverage-guided fuzz, configured providers and GPU pixels
  remain open.
- **#179 audio:** `packages/audio` 43/43, Player 185 tests and focused Game audio
  tests cover four-codec bounded streaming, hour-long loop memory, nonblocking
  producer, allocation-free mixing, pause/restore, save cursors, pitch following
  game speed and scene playback; upstream #2337 seek latency and physical devices
  remain open.
- **#180 animation:** `packages/animation` 42/42, focused Game/Player/Editor tests
  cover data-authored state/transition graphs, root motion and Studio preview;
  Room demo compiles but cannot link without the native Jolt libraries here.
- **#186 mesh/cutout:** Player 185 tests, focused render3d and game_shader 6/6 pass;
  GPU benchmark/readback oracles remain hardware-gated.
- **#187 lighting:** mounted scene-view/tile-pane lighting oracle, `tile_depth`
  exact probes and `day_night_lamp` example added; level2d 15/15 and mounted oracle
  test pass. Both examples compile on the exact pin, but runtime stopped before
  rendering because `wgpu-native` was not available to the isolated example build;
  real-GPU/physical display qualification remains open.
- **#192 export targets:** target-aware scene packaging, image/header validation
  and refusal reasons added; `packages/export` 20/20, CLI 2/2 and script 6/6 pass;
  running packages on other real systems remains external.
- **#193 web scenes:** world-profile payload/payload-builder and fresh Garden CLI
  ZIP verifier/multipart checks added; CLI focused tests pass; native Jolt Hop/Room
  browser physics remains explicitly refused and full browser execution pending.

## December 31 - Git plugin Studio flow (#191)

The World panel's Git plugin flow now has an actual Radish Driver test in
`editor/desktop/src/plugin_git_ui_tests.ct`. It creates a real local tagged Git
repository, loads a project against an explicit `LocalFixture` transport, and
drives the rendered form and plugin panel: a project `plugins.sprout.json`
catalog fills the form without installing, a missing tag reports a bounded Git
reason beside the form, a pinned tag installs and appears as game code, update
checks report no newer tag or a reviewed compatible tag, applying the review
pins the new commit, an incompatible `sprout_game` range is explained before
any install/build, and removal previews leftover component/resource/disabled
system settings before project cleanup and exact undo. Install/update results
also appear as an inline form notice instead of only in the console.

To verify with the exact pinned toolchain:

```sh
carrot lint editor/desktop --deny-warnings
carrot test packages/script_host --locked --filter 'Git plugin input'
carrot test editor/desktop --locked --filter 'real dialogs'
```

The new GUI test passes on the exact pinned toolchain `46770beb526b` (local
tagged repository, with `CARROT_HOME`/`CARROT_PACKAGES` passed through Carrot's
test isolation). `packages/script_host` passes 67/67 and
`carrot lint editor/desktop --deny-warnings` reports no warnings. The same
Git/Carrot resolution path is used; a live public HTTPS repository and public
server response remain unqualified.

## December 31 - Data rename across screens and files (#189)

Data entry renames now include typed `DataId` values inside screen and widget-piece
event payloads in the same checked, reversible file batch as data, scenes and
prefabs. Studio's **Used by** and the CLI preview report screen/piece files that
name the entry. Data file moves remain checked no-overwrite relocations and are
now available from the CLI with `rename-data --old-file ... --new-file ...`
(preview, `--apply`, and `--json`); Studio and the CLI list code literals that
name the old path with file and line without rewriting them.

Focused tests were added in `packages/script_host/src/data_rename.ct`,
`editor/desktop/src/data_ui_tests.ct`, and `cli/src/main.ct`. On the exact pinned
toolchain `46770beb526b`, `packages/script_host` passes 67/67 (including the
typed screen/widget payload rename and CLI-facing service tests), the Studio
Data-panel rename test passes, and the CLI `rename-data` focused test passes
1/1. The existing 10k-row bulk pipeline measurement (local at the earlier pin)
is not a reference-PC Studio latency claim; the reference-PC under-0.3s budget
remains open.

## December 31 - Tile level crash recovery (#190)

Tile levels now keep independent crash-recovery drafts per project-relative
file, separate from the entity scene journal. A dirty open level publishes its
draft after 1.5 seconds idle; reopening offers **Recover edits** (dirty, fresh
undo) or **Use saved file** when the saved base is unchanged. Saving, undoing
back to the saved revision, or explicitly discarding retires only that file's
draft and blocks older queued worker writes; other open levels keep their own
history and recovery. **Discard and close** removes open code and level
recovery copies.

Added service coverage for clean-undo retirement versus a queued write and
cross-file isolation, plus a Studio test that journals two dirty level tabs,
retires one on undo, recovers both sequentially across restart, and saves one
while the other stays dirty and recoverable. On the exact pinned toolchain
`46770beb526b`, `carrot test editor --locked --filter 'clean undo retires'`
passes 1/1 and the Studio tile suite passes 11/11 (including named level tabs,
recovery, save conflict, per-file journaling across restart, pointer gestures,
and tile painting). Running the tile tests also caught and fixed a pinned-Radish
layout regression where the tile canvas stayed 80 px wide; it now stretches to
the dock pane. No long-running interactive GUI crash soak was performed.

## December 31 — Desktop export media selection (#192)

The desktop scene exporter now reports authored media references and can skip
unreferenced assets when requested. A no-build preview and repeated
`--file` keep rules use the same file plan as the ZIP. `data/` always stays.

The package regression exercises the default and trimmed plans, including
an authored model, audio, screen image, icon, data directory and dynamic
keep rule. The native export workflow additionally compares the true CLI
preview with the actual archive. The `linux-floor` check inspects the player
and bundled ELF libraries without running them. The generic exported Pong
ZIP (297,973 bytes) from Debian 13 needed glibc **2.34** and completed its
487-tick, 3:1 replay using the Debian 12 **2.36** loader and libraries. This
used the older userspace on the cloud kernel, not an older desktop with its
own graphics stack. Standalone programs now also accept explicit desktop
target triples. From Linux x64, the real CLI exported a **266,612-byte** Linux
ARM64 Pong ZIP with the Debian 12 ARM64 sysroot. The extracted ARM64 executable
ran the same 487 ticks and 3:1 outcome under QEMU user mode. This is not a
physical ARM64 or Windows/macOS run. Cross-OS **Studio scene** packaging and
full Studio scene replay on an older Linux desktop remain open.
## Deterministic simulation (#158)

- `packages/game/examples/deterministic_ticks.ct` runs a real registered fixed
  system 100,000 times and verifies the whole-run history against an independently
  calculated integer oracle, not the result of a second invocation of the same
  executable. Linux x86-64 Release, compiler `b3790790df51`:
  `sprout-determinism-v1 ticks=100000 hash=15486172965225692437`.
  The [original four-native-host run](https://github.com/RicardoMilos7/Sprout/actions/runs/52628805215)
  passed Linux x64 and arm64, Windows x64, macOS arm64, and the final comparison
  on Carrot `b3790790df51`. At the current pin `21d84931de7f` the integrated
  revision `df8d7d0` ran all 100,000 ticks on Linux x86-64 Release and matched
  the same digest and independent integer oracle. All-target Game source
  checking and all nine Python receipt/trace tests passed; the other native
  platforms still need receipts at the current pin.
- Game tests cover exact numeric boundaries and save/inspector round trips,
  independent saved streams, nonportable nested fields, excluded presentation
  data, compact digest parity, canonical order and first field differences.
  Linux x86-64: native Game Debug and Release each 115 passed (8 existing
  ignores), Studio field/inspector tests 8 passed, exact-pin Studio all-target
  source check passed, and 9 independent Python receipt/trace tests passed.
  [Commands and simulation rules](guide/deterministic-games.md).
- At the current pin `ad09f0d535b6`, revision a83938f, all four hosts (Linux x86-64 and ARM,
  Windows x86-64, macOS ARM) agreed on all 100,000 ticks:
  `15486172965225692437` ([run 53163201000](https://github.com/RicardoMilos7/Sprout/actions/runs/53163201000)).

## December 29 — Two players over a bad network (#58)

Measured on Windows 11 x64. The same check runs on Linux and macOS in the M0 workflow.

- **Code:** `NetServer` and `NetClient` in `sprout_net`, `sprout_net_link` (TLS to join,
  then sealed UDP or a WebSocket), and `games/net-demo`.
- **Evidence:** [settings, divergence and bandwidth](../games/net-demo/README.md) at
  150 ms each way and 5% loss, over real sockets, with a cut connection in the middle.
- **Found on the way:** the time of a way there and back was taken from the handshake with
  its repeats, so lost messages waited up to two seconds; only pings counted as a sign of
  life; noise from strangers took the places of joining players.
- **Not shown:** two people on two computers, a real bad network, and a web game inside a
  browser.

## December 28 — Readiness fixes and release preparation

- **Crash isolation (#100):** real Studio child-crash tests preserved unsaved
  scene and source on Linux x64, Windows x64, and Apple Silicon macOS. See
  [native receipts](../packages/editor_play/README.md).
- **Inspector (#137, #138):** a rename confirmation appears only on a changed
  nonempty trimmed draft; no-op confirmation does not create an Undo entry.
  Add component and the entire picker now follow all Inspector cards. Nine
  focused real native Linux Studio Driver tests passed; the other desktops
  remain CI qualification, not physical display evidence.
- **Game scale (#124):** typed independent row-system workers and the owned
  data/commit boundary preserve deterministic results. Native tests exercise
  concurrent rendezvous and serial comparison; the raw `Cell` API remains
  serial instead of exposing an unsound shared world. The new benchmark measures
  actual Stage work at 1k/10k/100k; the full performance budget is still gated.
- **World and debugger (#122, #126):** validated schedule edges, paged checks,
  timings, source edge editing and schema-aware rename are integrated. The
  actual Carrot LSP field-rename oracle changed two scenes and a prefab, left
  unrelated fields intact, and supported byte-exact Undo. Native debugger
  races have protocol coverage; Linux attach is denied by this host and the
  Apple hardware/backend gate still needs a result.
- **Updates / starter games (#136, #129):** public GitHub release metadata is
  fetched off the UI path, with stable/preview selection, rate-limit and offline
  handling. Six focused native policy/transport tests passed; signing/install
  remains a separate release gate. The Project Hub creates component-based
  games from four options. Independent generated Cliff Hop and Seed Run
  projects completed their native game-library play tests; additional hosted
  export/physical platform checks are separate.
- **Release preparation (#130–#133):** searchable versioned API/guide, migration
  instructions, changelog, contributor and security guides, additional desktop
  export notices, and a project-backup primitive are in place. The owner selected MIT for Sprout. Actual signing credentials must be provisioned by
  the maintainer, and previous-release/first-time player gates remain open.

## December 27 — Games as an entity component system

Measured on Windows 11 x64. Linux and macOS have not run this yet.

- **Code:** `sprout_game` replaces per-object scripts. `#[component]`, `#[system]`,
  `#[resource]` and `#[event]` mark the parts of a game in any file, and Sprout writes
  the code that joins them. Systems run on `sprout_ecs` tables, one after another, in an
  order set by phase, file, `after` and `before`.
- **Studio:** the World panel, beside the scene tree, shows every system with what it changes, reads, hears and
  sends, and each component, resource and event with who uses it. The Inspector edits the
  fields of components, also in a game that is running, and creates new ones as Carrot
  files from 20 templates.
- **Evidence:** in the real window a component made while the sample game ran got its
  file, was built in and showed its live values on the selected object. State survives
  reloads; events still under way do not.
- **Scenes:** `set_game_component`, `set_resource` and `set_system` replace `set_script`.
  Older scenes load, with each script as the component of the same name.

## December 27 — A game window beside Studio

Measured on Windows 11 x64 at 2560×1440, 165 Hz. Linux and macOS have not run this
yet, and no physical controller was connected: controllers are covered by event tests.

- **Play** opens the game in its own process and window, with stop, pause, next frame,
  restart, speed, 2D/3D, free camera, input device, statistics, frame rate limit,
  aspect, size, fullscreen and on top. See [the game window](../editor/README.md#the-game-window).
- **State:** Studio and the window say whether the game is starting, building, running,
  paused, failed or not responding. The edit scene stays visible and editable, and
  messages no longer appear in the status bar.
- **Evidence:** the real window kept 165 fps with the sample game, took key messages to
  a win, and survived resizing, fullscreen and minimizing. `--play-smoke`,
  `--play-capture`, `--game-capture` and `--game-smoke` pass, and
  `sprout-preview-probe --games` covers printing, crashing and hanging games.

## December 27 — Game scripts that reload while playing

The script API of this entry has been replaced by the components and systems above.

Measured on Windows 11 x64 with Carrot `ac1c0f333a45`. Linux and macOS have not
run this yet.

- **Scripts:** `sprout_script` attaches Carrot structs to scene entities, with
  movement, spawning, messages, timers, controls, shared values and repeatable
  randomness. An error stops one script, not the game.
- **Live edit:** `sprout script run --watch` rebuilds and swaps the code while the
  game plays. An edit to the sample was running after 1.0–1.1 s; the target is 1 s
  and the limit 3 s. Inside this 80-member workspace, resolving dependencies adds
  about 2 s to every build. State survives, no frame is
  lost, and a broken edit leaves the old code running.
- **Studio:** Play runs the project's scripts in the isolated child and shows the
  live objects in both scene panes, with keyboard controls, script logs and shared
  values. The inspector attaches scripts and edits their settings.
  `--play-capture` wins the sample game with key events and checks that the edit
  scene is unchanged. Nobody has yet played it by hand in a window.
- **Soak:** 1,000 swaps left private memory about 70 KiB above the first reading,
  flat over the last 400.
- **Scenes:** the new `set_script` command stores a script and its settings per
  entity, with undo. Older scenes load unchanged.
- The M4 gate is still open: it asks for the platformer to be edited while it
  runs, and this was shown on `games/script-demo`.

## December 26 — HDR, textured models and allocation-free jobs

Measured on Windows 11 x64 with an AMD Radeon RX 7800 XT (DirectX 12), Carrot
`548149280f38`. No other GPU has run this yet.

- **HDR:** the renderer can keep linear light in a 16-bit float target and apply
  exposure, bloom and tone mapping afterwards. At 1920×1080 tone mapping took
  about 24 µs of GPU time, and bloom 84–88 µs more. The portable 8-bit path is
  unchanged.
- **Models:** GLB import keeps normals, tangents, UVs, materials and embedded
  images, and the renderer draws all five glTF maps: base color,
  metallic-roughness, normal, occlusion and emissive. One model is limited to 8 MiB including its decoded images.
- **Jobs and scheduler:** parallel dispatch no longer allocates during a frame
  (100 frames used to add about 3,300 allocations).
- **ECS:** component access uses checked downcasts. Unsafe blocks fell to two,
  with the same speed: 176 → 179 µs median for 100,000 entities.
- **Reflection:** fixed-size arrays can be saved, and `f32` loads in browsers.

## December 26 — Studio redesign, scene shapes and settings

- Studio has a new interface with an original icon set and app icon, a scene
  tree, an inspector for transform, mesh, colour and Actor fields, menus,
  a command palette with shortcuts, and Settings with three themes.
  Settings are stored per user, outside the project.
- Scenes can carry an optional appearance per entity through the new
  `SetVisual` command. Older scenes load unchanged.
- 3D and 2D views draw the authored shapes with shadows, contact shading and
  smooth edges. Objects can be dragged directly or by move arrows, with
  snapping and one undo step per drag.
- On Windows the top bar is also the title bar: it has the window buttons and its
  empty parts drag the window. Other systems keep their own bar. It holds the
  logo, File and View on the left, the play controls at the exact centre of the
  window, and Save, search and Settings on the right. Add and the pointer tools
  sit above the scene, and the tile map is a tab below it. The window title names
  the open project.
- Every panel closes from its tab. A right-click menu on the tabs turns panels
  on and off. New projects start with only Assets and Console below the scene.
- Fixed a rare hang where Pause stayed disabled during a preview: each play
  command had started another polling timer. 2,634 parallel play smoke runs
  passed afterwards; 7 of 870 failed before.
- Physics packages on Windows link the static MSVC runtime that Carrot uses;
  their tests failed to link before.
- Checked on Windows 11 with a Radeon RX 7800 XT: 72 desktop tests in release
  mode, the GPU, window and play smoke tests, and 76 of 77 workspace packages
  in debug mode. The remaining one, `sprout_editor_desktop`, overflows the 1 MB
  Windows stack in 5 debug tests (23 before this change). Linux and macOS were
  not run for this change.

## December 26 — Studio interface and interaction performance (#98)

- Native Studio defaults to neutral near-black chrome, embedded proportional
  Carrot Sans, readable selection, separated project and edit controls and
  docked 2D/3D/tile views. A compact workspace preserves the desktop split
  layout and exposes the same real panes. The active saved document tab is
  restored; browsing a non-document compact panel is navigation state.
  Final integrated native Studio **49/49** tests (no cached verdicts), strict
  lint and locked build passed. Five actual rendered captures: [2D](../editor/studio.png),
  [3D](../editor/studio-3d.png), [tiles](../editor/studio-tiles.png),
  [compact](../editor/studio-compact.png), [asset details](../editor/studio-assets.png).
  Real software Vulkan: eight ordinary chrome-only frames per scene changed
  zero scene pixels and caused no scene resubmit; 2D navigation changed
  19,298 pixels, 3D navigation 17,689, grid toggle 8,685. Actual overlapping
  asset dropdown pixels matched independent Radish chrome; dismiss restored
  the unchanged cached scene. Isolated play child exited 0 with authored
  snapshot unchanged. Physical desktop validation and hosted CI remain open.
- Searchable folder/kind/type-indexed asset catalog preserves UUID selection;
  scanning validates canonical paths and bounds. Actual Project/catalog/media
  tests passed **10/10 Debug and Release** with clean lint. The same runtime
  importer supplies alpha-checkered images, signed PCM waveforms and a bounded
  static mesh wireframe. No project code or shell commands run for previews.
- [Singleton edit benchmark](../packages/commands/bench/README.md): actual
  public 10,000-entity single-command batch median apply **150.036 → 0.220 µs**
  and undo **152.269 → 0.210 µs** in the first of two controlled A/B pairs.
  Second pair apply **143.476 → 0.230 µs**, undo **146.060 → 0.210 µs**.
  All 804 sampled pairs had exact checked edit/undo/redo state; native commands
  suites **20/20 Debug and Release**. This eliminates the unnecessary full
  scene clone for a singleton batch; multi-command atomic behavior is unchanged.
  It is a command-layer measurement, not an equivalent screen-latency claim.
- [Actual 10k-entity Studio profile](../editor/desktop/bench/README.md):
  the earlier integrated redesigned baseline (before the final tab adjustments
  and command optimization) committed 100 samples each of select/page/nudge/undo.
  CPU p50 **2.911 / 3.038 / 3.742 / 3.895 ms**; p99 **7.220 / 8.984 / 8.179 /
  8.497 ms**. Actual software Vulkan fenced p99 **30.501 / 20.222 / 34.283 /
  40.216 ms**, so the 16 ms physical gate is not met or claimed. An earlier
  noisier CPU pass also missed that budget. Idle diagnostic: 12 wakes, zero
  redraws in three seconds; CPU ticks unobserved (CPU mode) or one tick at 100 Hz
  (software GPU mode), with 0.333 percentage-point resolution. Not the OS/window
  hardware idle gate.
- Pinned Carrot issues [#2132](https://github.com/RicardoMilos7/carrot/issues/2132)
  and [#2133](https://github.com/RicardoMilos7/carrot/issues/2133) document shared
  hover-color tokens and missing public free-tooltip overlay bounds. Studio
  uses contrasting primary action overrides and actual clipped portal regions;
  tooltip geometry remains an upstream API gap.

## December 26 — current development checkpoints

Linux x64 with exact Carrot dev `857d02a0e024`, LLVM 23.1.8. The owner's
later Windows work is retained below; the following is additional measured
work, not a declaration that all milestones or all desktop CI passed.

| Area | Verified result / current limit |
| --- | --- |
| [ECS](../packages/ecs/bench/README.md) | 31/31 native Debug/Release, ASan/UBSan fixture and three browser-target Wasm/Node executions. 64-archetype structural churn median **0.863 → 0.188 ms**, full match ordered query **1.404 → 0.339 ms**, opt-in rare 100-of-100k packed query **855 → 2.72 µs**. Dense motion improved all 14 paired medians; confirmation **0.372 → 0.310 ms**. One noisy p99 run exceeded the 2 ms gate, so no universal latency claim. No new heap allocations over warmed churn/query cycles. Windows x64/Apple Silicon type checks only. |
| [Skinning](../packages/animation/README.md) | Reusable validated world/palette buffers: 22/22 Debug/Release, exact 192-bone frame oracle, median 78.609 → 72.930 µs (7.2% lower), p99 slightly worse. One vs 1,000 evaluated frames both **11 heap requests / 1,860 bytes**, all setup. Direct TRS then improved eight CPU-paired medians, pooled **72.479 → 49.564 µs** (31.6% lower), p99 139.620 → 96.375 µs, 23/23 both profiles. |
| [2D rendering](../games/sprites-demo/README.md) ([#26](https://github.com/RicardoMilos7/Sprout/issues/26)) | Actual software Vulkan pixels; 100k sparse tint update **400,000 → 8 bytes**; next clean frame zero. Submit p50 175 → 119 µs; completion p50 43.558 → 45.399 ms, p99 164.690 → 132.897 ms. No physical 60 FPS claim. |
| [3D rendering](../games/mesh-demo/README.md) ([#42](https://github.com/RicardoMilos7/Sprout/issues/42)) | Actual GLB depth, alpha and motion passes; directional, point, spot lights tested on software Vulkan. Retained 10k true triangles: camera/instance upload **1,440,176 → 176 bytes**, same 96 changing material bytes; 600 completed frames and 120k correct final probes. Software queue-fenced p50 24.361 → 23.844 ms, p99 115.918 → 72.544 ms. Actual cascade atlas pixel oracle (off-view caster, near/far receivers, masked restore) passes. 1920×1080 with four 2048² cascades and 10k true triangles: all 20k interior/exterior probes correct; software p50 cached 99.165 ms, full-refresh 121.334 ms. Actual procedural sky and authored panorama orientation, occlusion/blend and invalid-motion pixels also pass. Float HDR with bloom ([#97](https://github.com/RicardoMilos7/Sprout/issues/97)) and textured GLB import ([#96](https://github.com/RicardoMilos7/Sprout/issues/96)) verified on one physical GPU, with all five glTF material maps. Hardware frame-budget gate remains. |
| [Clustered forward+](../games/mesh-demo/benchmarks/lavapipe-clustered.json) | Actual bounded GPU binning, exact reference/overflow fallback, 114,363 original pixel comparisons. Nine release pairs: 544-light 131×97 software frame p50 **21.620 → 2.011 ms** retained (4.860 ms rebuild), p99 77.235 → 5.615 ms retained (16.198 ms rebuild). Every 12,707 illuminated pixel matches reference. This is a deliberately small llvmpipe scene, not a physical 1080p claim. |
| [Smooth edges](../games/aa-demo/README.md) ([#74](https://github.com/RicardoMilos7/Sprout/issues/74), [#78](https://github.com/RicardoMilos7/Sprout/issues/78)) | FXAA, SMAA, SSAA, TAA and temporal upscaling from 50 % against a 64-sample reference on a Radeon RX 7800 XT: turning camera 31.3 dB unsmoothed, 36.5 dB with four times the pixels in 3.20 ms, 37.2 dB with TAA in 2.40 ms at 1080p. 2D MSAA, alpha to coverage and analytic coverage. 3D MSAA with smooth holes in cutouts: 38.5 dB for the turning camera, about 0.1 ms more than unsmoothed at 1080p; on Vulkan without the holes (carrot#2264). |
| [Bounced light](../games/trace-demo/README.md) ([#73](https://github.com/RicardoMilos7/Sprout/issues/73), [#77](https://github.com/RicardoMilos7/Sprout/issues/77)) | Four tiers against 2048 paths a pixel at 960×540 on a Radeon RX 7800 XT, whole frame: raster 20.8 dB in 0.6 ms, baked 28.7 dB in 1.1 ms, probes 28.7 dB in 1.3 ms, screen space 28.9 dB in 1.5 ms, rays 28.9 dB in 1.4 ms (low) to 31.6 dB in 3.0 ms (high) with ray tracing hardware, and 1.9 to 10.0 ms with the same picture without it. A dark cell beside a sunny room gets 12 % too much light from probes, and 494 % from raster. Bounced light follows a change within 12 to 30 frames. A tier that fails hands over to the next. On Direct3D 12 the hardware needs `dxcompiler.dll` on the computer; without it shaders follow the rays. |
| [Time of a game](../packages/game/README.md#pause-and-speed) ([#155](https://github.com/RicardoMilos7/Sprout/issues/155)) | Tested on Windows x64: speeds 0 to 10 without a lost step, a rate changed from 240 to 10 while playing, 0.4 of real time where 4 of 10 steps fit, a time limit for each frame, saves, and physics, animations, timers and sounds that follow or do not. |
| [Clusters](../games/clusters-demo/README.md) ([#76](https://github.com/RicardoMilos7/Sprout/issues/76)) | 96 rocks of 519,168 triangles on a Radeon RX 7800 XT at 1080p with sun shadows, whole frame on three camera paths: every triangle 30 to 36 ms, whole meshes of five sizes 9 to 28 ms, clusters chosen on the card 2.2 to 3.3 ms, with 4 to 5 million triangles. 1.6 to 5.5 dB below the finest mesh against a smoothed reference, and at most 0.9 pixels off. The card and the processor choose the same clusters, and every surface is closed, also with pages missing. Not tried in browsers and on phones, which draw whole meshes. |
| [Data files](game-data.md) ([#153](https://github.com/RicardoMilos7/Sprout/issues/153)) | 10,000 entries in 20 files (2.6 MiB) on the reference PC: read 7 ms, checked and started 78 ms, a change taken over in 77 ms; 8, 281 and 311 ms in a debug build (`carrot run packages/game --example data_speed --release`, which fails above 1 s). Changing one entry in Studio 0.1 s, all of them at once 1 s. An exported `games/data-demo` plays from its package alone on Windows x64. Browsers cannot read the folder yet. |
| [Tables, lists and trees](game-screens.md#tables-lists-and-trees) ([#141](https://github.com/RicardoMilos7/Sprout/issues/141)) | 10,000 rows and 12 columns at 1920×1080 on the reference PC, release: a frame that scrolls 1.2 to 1.6 ms with its picture (99 % below 2.6 ms) while other programs kept the processor at 85 %, sorting and searching 3 to 5 ms, a quiet frame of the game 1.4 ms, and a day that changes 400 rows 8 ms in the game (`carrot run packages/player --example table_speed --release`, `carrot run games/realm-demo --example day_speed --release`). Opening the table takes 0.15 s. Not tried with a real screen reader; the tree of names and roles is tested. |
| [Text with colours, icons and links](game-screens.md#text-with-colours-icons-and-links) ([#144](https://github.com/RicardoMilos7/Sprout/issues/144)) | A log of 5,000 lines of different heights at 1920×1080 on the reference PC, release: a frame that scrolls 1.0 to 1.2 ms with its picture (99 % below 2.3 ms), a page at once 3.3 ms, opening it 95 ms (`carrot run packages/player --example text_speed --release`). Chinese, Japanese, Korean, Arabic, Hindi and Thai come from the fonts of the system; some punctuation and marks are placed wrongly on Windows ([carrot#2350](https://github.com/RicardoMilos7/carrot/issues/2350)). Not tried with a real screen reader. |
| [Tooltips](game-screens.md#tooltips) ([#142](https://github.com/RicardoMilos7/Sprout/issues/142)) | On elements, words, cells, titles and places of a 2D and a 3D world, inside each other, by pointer, keyboard and controller (`carrot test packages/player`, `games/realm-demo`, `games/atlas-demo`). With tooltips on 30,000 cells, a frame that scrolls, a quiet frame (1.4 ms) and a day (8.6 ms) cost what they did before. Not tried by hand with a real controller, a touchscreen or a screen reader. |
| [Windows, menus and dragging](game-screens.md#windows-and-dialogs) ([#143](https://github.com/RicardoMilos7/Sprout/issues/143)) | Moving, resizing, stacking and closing windows in order, their places after a restart, dialogs, menus, choices, tabs, drags between lists, windows and a 2D and a 3D world with refusals, shortcuts and shared keys (`carrot test packages/player`, `packages/game`, `games/realm-demo`, `games/atlas-demo`). The ledger of 10,000 provinces costs what it did before: a quiet frame 0.9 to 1.2 ms, a day 6 to 9 ms, side by side with the earlier version (`day_speed`). Not tried by hand with a real controller, a touchscreen or a screen reader. |
| [Authored diffuse probes](../games/mesh-demo/benchmarks/lavapipe-diffuse-probes.json) | Actual bounded 112-byte SH volume records, 40,960 CPU/GPU pixel comparisons including signed-lobe cancellation, optional clustered coexistence. Software 256×192 completed p50 ordinary 1.018 ms, one probe 2.215 ms, 27-probe interpolation 4.915 ms (cost, not a speedup or dynamic/specular GI claim). |
| [Ambient occlusion](../packages/render3d/README.md) | Actual current-depth SSAO, 4/8/16 hemisphere samples in world units. 101,376 independent reference pixels and 3,072 byte-exact direct/emissive preservation pixels pass native Debug and Release, 25/25 renderer tests. Actual software 256×192 completed p50 off/4/8/16 taps 1.112/3.617/4.573/5.505 ms; same-output 8-tap position-only depth prepass 4.410 → 3.774 ms (14.4% lower), no p99 win. No readback in normal use or physical GPU budget claim. |
| [Temporal resolve](../packages/render_advanced/README.md) ([#74](https://github.com/RicardoMilos7/Sprout/issues/74)) | Actual GPU history, depth and motion rejection, YCoCg variance clip and cut reset. 32 controlled motion/disocclusion/cut cases, max CPU/GPU channel delta 0. Separate subpixel jitter and geometric movement. Dynamic resolution/upscaling and hardware quality/timing gates remain. |
| [Native physics](../packages/physics/README.md) ([#43](https://github.com/RicardoMilos7/Sprout/issues/43)) | Sharded bounded contact collection: two actual 5k-body p50 pairs 50.191 → 31.501ms and 31.952 → 23.249ms; p99 regressed. Real native Jolt World3D uses shared persistent workers, casts/joints/CCD/contacts and CharacterVirtual (stairs/walls/jump/slope). 21/21 Debug/Release, four native C/C++ tests (owned bridge ASan+UBSan; upstream archive not instrumented), exact serial/parallel oracle, 360-tick [native gameplay example](../games/physics3d-demo/README.md). Opt-in solver budgets cut 5k-body peak RSS 74,288 → 42,736 KiB (-42.5%), p50 23.154 → 19.149ms, p99 163.940 → 81.022ms; still above budget. Actual Jolt static triangle terrain and debug geometry added; bulk 5k-body spawn plus first simulation step **130.803 → 4.670 ms** and **126.708 → 4.527 ms** in two 17-pair runs (28× median, exact states); spawn alone ~10% slower. 26/26 final Debug/Release, four native tests and owned bridge sanitizer scope. Remaining warmed quadtree allocation requests traced to upstream Jolt. Portable CPU package remains a preview, target p99 and 1,000-active-body hardware gate open. |
| [Sprout Studio](../editor/README.md) ([#38](https://github.com/RicardoMilos7/Sprout/issues/38)) | Actual Linux Radish executable; 19/19 UI tests (pick/ctrl selection, reflected edits, undo/redo, layout, pixels, asset paging, native service actions, project path/close guards). Perspective/top/front/right views, GPU grid/axes and fit-to-selection; grid toggle changed 6,588 actual pixels and orbit 14,190. Real offscreen Vulkan 2D and depth-tested 3D compositions captured. Actual same-executable Play child materialized three authored entities, pause/step/resume/reap, byte-identical edit scene. Durable recovery is now integrated: delayed autosave sidecar, explicit restore/dismiss, safe handling of corrupt or externally changed saved bytes, close-with-recovery and undo-to-clean. Native headless recovery library 19/19 Debug/Release, actual Studio 23/23 with verdict cache disabled; Windows/Apple source checks for recovery library. Native asset inspector uses actual cooked PNG/WAV/GLB preview and bounded text. Final integrated Studio **29/29** native tests, latest strict locked typecheck/lint, native child and GPU captures passed. Native GPU smoke skips scene submissions on 8/8 unchanged-chrome updates per viewport and redraws after camera navigation. GPU pixel golden samples three authored colored glyphs, matches eight chrome-only frame updates per pane, and detects 512/1,588 changed pixels after pan/orbit. Strict lint and native build passed against current renderer; cloud window socket policy prevents a physical-window claim. Actual Xvfb native smoke configured in CI. |
| [2D level service](../editor/LEVELS.md) | Shared real LevelSession, atomic project-local saves with exact base fingerprint, undoable ordered brushes, visible culling, coordinate mapping for square/isometric/hex, bounded palette/atlas animation. 30/30 editor Debug/Release and desktop cross-target source checks. Actual mounted Studio Tiles pane, real before/after painted RGBA, middle-pan, continuous drag as one undo, separate scene/level saves and conflict guard in final 29/29 Studio suite; [actual garden capture](../editor/studio-tiles.png). Plain swatch rendering, not textured atlas. Level-specific crash recovery remains distinct from entity scene journal. |
| [3D authoring](../packages/editor3d/README.md) | Native ordered viewport intents and clipped picking, controls preserving axes, 15/15 Debug/Release, separate 801-box independent SAT oracle. Exact marquee clipping replaces 220 plane-triple solves with bounded edge checks. Display-window timings not measured. |
| [Remote tools](../packages/remote/README.md) ([#40](https://github.com/RicardoMilos7/Sprout/issues/40)) | Interactive authenticated, bounded UTF-8 JSON-RPC/MCP stdio before EOF; no argv credentials. Real tests exercise level brush/undo/load, ECS snapshot, 8 reflected 3D commands, PBR/transforms/terrain, exact u64 IDs, invalid/oversize input without mutation, and repeated native 3D replay checksum. Remote now also shares the actual isolated ECS preview: 60 steps moved from (1,2) to (3,1), edit scene unchanged; pause/resume/restart tested. Explicit scene.preview_image now produces bounded real software Vulkan PNG data, including MCP image content; 3,072/3,072 exact pixel checks across edit/preview states. No file writes or arbitrary game framebuffer claims; missing provider returns GPU-unavailable and leaves headless commands usable. Explicit loopback-only single-peer RPC now passed actual IPv4/IPv6 auth, peer refusal, 15s idle and oversize closure on native Linux. |
| [Navigation](../packages/nav/bench/README.md) | Reused epoch-keyed A* scratch; 256 routes across 274 polygons p50 2.168 → 1.692 ms and 3,858 → 2,834 heap requests, exact digest/waypoints. 24/24 Debug/Release, actual browser-target Node replay, cross-target Windows/Apple source checks. |
| [Terrain brushes](../packages/editor3d/README.md) | Atomic sparse deltas replace full-grid clone and scan. 64 localized edits on 512² grid median 31.469 → 0.396 ms, p99 35.998 → 0.988 ms; same VM diagnostic, 18/18 native both profiles. Overflow/invalid dimensions leave state unchanged. |
| [Asset stream](../packages/asset_stream/bench/README.md) | 512 resident assets, 32 ticks with one pending mock read **1.654 ms → 1.512 µs**, heap requests 40,736 → zero; idle frame 1.638 ms → 0.220 µs. 10/10 Debug/Release, Wasm/Node matching poll/asset oracle and desktop cross-source checks. This isolates queue bookkeeping; no real media I/O speedup claimed. |
| [World streaming](../packages/streaming/bench/README.md) | Exact 143,529-event million-offset traversal; 32 moving ticks p50 2.847 → 1.443 ms, p99 7.894 → 2.556 ms. Settled 2,197-cell scheduling batch 7.092 ms → 1.652 µs and 141,408 → zero heap requests. 21/21 Debug/Release and actual browser-target Node; excludes real I/O or frame rate. |
| [Math composition](../packages/math/README.md) | Direct term-order-preserving matrix composition including signed zero and overflow; 1,024 varied bit-level references, fresh math/consumer/animation tests. Reusable skinning after direct TRS p50 34.492 → 31.828 µs in ten paired runs, nine improved; exact bit semantics retained. |
| [Mixer](../packages/audio/bench/README.md) and [acoustics](../packages/acoustics/bench/README.md) | 14/14 each Debug/Release, exact PCM/order and coefficients. 2,048-frame 4/128 active voices p50 0.411 → 0.087 ms, idle 0.333 → 0.027 ms; saturated case unchanged. 128-zone 256 coefficient queries p50 6.630 → 1.944 ms, p99 unchanged, zero warmed allocation requests. Synthetic CPU workload, not physical audio latency. |
| [Replication codec](../packages/net/bench/README.md) | 27/27 Debug/Release and actual browser-target Node tests, locked x64 Windows and Apple Silicon source checks; 1,024 entities/32 offline round trips p50 **39.746 → 7.716 ms** (~81% lower), p99 53.693 → 23.217 ms. Exact pre-existing 3,517-byte raw delta and decoded states, overflow/duplicate defenses; this raw delta exceeds the packet MTU and is not network throughput. |
| [Fern Terrace native game](../games/fern-terrace/README.md) | Original actual Jolt 3D gameplay route, native capsule/terrain/camera-cast and three-seed goal. Four headless deterministic/native logical input tests both Debug and Release; real Vulkan start/won frame, 300 ticks, 3 seeds, one jump, 0 deaths, won. Actual HUD, projected collectible/avatar/goal pixels and 112,776 scene-changing pixels validated. Native WASD/QE/Space/R/Esc host implemented; on a Radeon RX 7800 XT at 1920×1080 a frame takes 0.7 ms (p99 1.3–1.7) and the window shows 165 a second ([frame times](../games/fern-terrace/README.md#frame-times)). |
| [CLI import/export](../cli/README.md) | Explicit project-scoped real cooker and deterministic SPK1 pack (six PNG/WAV/GLB/authoring/original asset fixtures); no-clobber, scoped paths and dependency failure tests. Actual native desktop ZIP extracted and original Pong replay matched 487 ticks score 3:1. Actual browser ZIP extracted and checksum-pinned Chrome 159 local isolated-container run passed 512 exact WebGPU and 512 presented canvas pixel checks. Native Windows/macOS export runtime and mobile remain unverified/blocked. Hosted secure browser oracle configured. |
| CI/toolchain | Exact pinned compiler restored. Historical reload fixtures validate against their original pin while the production gate still requires the current pin. Check/test commands now start a bounded process per declared member to avoid memory accumulation. No locked targets, lints, tests or sanitizer gates removed. 18/18 Python tooling tests; six standalone lockfiles refreshed at pin and native viewport plus three browser locked source checks passed. Browser hosted setup now has a narrow root-owned pinned binary user-namespace fallback instead of requiring a missing system sandbox helper. Two integrated native source sweeps stopped to conserve shared disk/parallel build memory: 11/75 and 27/76 members passed with no observed failure before stop; these are not full workspace passes. Actual hosted results pending. Cache pruning is opt-in and limited to the dedicated hosted compiled-library cache between completed package processes. |

## M0 — bootstrap (in progress)

| Task | Evidence / remaining gate |
| --- | --- |
| [#2 Workspace & pin](https://github.com/RicardoMilos7/Sprout/issues/2) | Done: verified Carrot 0.12.1 dev (`831b822ad5d1`, LLVM 23.1.8 on x86-64 Linux); edition-2027 workspace; public clock example. |
| [#3 Roadmap/milestones](https://github.com/RicardoMilos7/Sprout/issues/3) | 95 distinct tracking issues created and verified (20 milestone gates, 75 tasks; acyclic 270 dependency references). Native GitHub milestone objects require an authenticated creation interface not available through the current connection; parent issues preserve exact gate/dependency order meanwhile. |
| [#4 CI](https://github.com/RicardoMilos7/Sprout/issues/4) | Desktop Linux, Windows, Apple Silicon macOS; debug/release, supported sanitizers, unsafe inventory, paired benchmarks; dedicated reload and browser jobs. Hosted results pending. |
| [#5 Build baseline](https://github.com/RicardoMilos7/Sprout/issues/5) | Done: 21 paired builds, empty target median/p99 497.88/1053.43 ms, no-change 52.11/80.42 ms. See [raw baseline](../benches/baselines/m0-build-linux.json) and [host receipt](reference-hardware.md). |
| [#6 Reload](https://github.com/RicardoMilos7/Sprout/issues/6) | Linux 1,000 debug and 10,000 release real image swaps, flat measured memory and sole image maps; seven rejected replacement probes preserved the active game. Other native OS runs pending CI. |
| [#7 Viewport](https://github.com/RicardoMilos7/Sprout/issues/7) | Pinned native executable, six native tests and software Vulkan offscreen oracle passed: marker moved, toolbar unchanged. Linux virtual-display CI added. Physical display timing/hardware acceptance remains open; no CPU readback in windowed path. |
| [#8 Platform triangle](https://github.com/RicardoMilos7/Sprout/issues/8) | Real headless Chrome SwiftShader WebGPU pixel/input checks and WebAudio PCM passed debug/release. Android two-ABI probe APK built/signed, iOS archives emitted; mobile GPU and audio are now available in Carrot and type-check here, but nothing has run on a device. Device test plan in [platform docs](../spikes/platforms/README.md). |
| [#9 Jolt](https://github.com/RicardoMilos7/Sprout/issues/9) | Linux 4/4 Carrot tests in debug/release; C/C++ ABI 2/2; actual eight-box demo settled. Six target archives checked and both Android SDK executables linked. Browser physics still needs Jolt built as a Wasm object; desktop native CI and Apple/device verification outstanding. |

**Carrot pin:** `548149280f3832d060ffb4eaf0e1a3635e47bbe0` ([receipt](../toolchain/carrot.json), updated from `857d02a0e024` onto Carrot `main`). Work is committed directly to `main` by the owner's instruction; no force pushes. See [M0 tracker #1](https://github.com/RicardoMilos7/Sprout/issues/1), [blocked work](blocked.md) and [friction log](friction-log.md). M0 stays open pending verification or a documented plan for each incomplete gate.

## M1 — runtime foundation (unblocked work underway)

- [#11 Core](https://github.com/RicardoMilos7/Sprout/issues/11): completed bounded generational handles, typed frame arena, variable/fixed clocks. 12 tests in both profiles; setup-only vs setup+10k churn = 2 allocations / 80 bytes each, so steady-state churn adds none.
- [#12 Math](https://github.com/RicardoMilos7/Sprout/issues/12): right-handed 2D/3D affine math, five Debug/Release downstream tests and runnable locked point demo; zero measured allocations.
- [#13 Jobs](https://github.com/RicardoMilos7/Sprout/issues/13): typed persistent work-stealing batches and browser serial fallback, 16 native tests in both profiles, including nested batches, 32-worker contention against inline results, and shutdown. Neither path allocates after setup. A heavy 128-job batch ran 3.3× faster on four workers than serially (Windows x64); tiny jobs are slower.
- [#14 Storage](https://github.com/RicardoMilos7/Sprout/issues/14) / [#15 Queries](https://github.com/RicardoMilos7/Sprout/issues/15): typed archetypes, sparse sets, generations/stable IDs, model/property and exact-drop tests, typed dense/sparse joins and access declarations. Linux release **100,000 3D entities over 201 frames: p50 0.469 ms, p99 0.706 ms; worst 1.388 ms**, 32-frame allocation proof zero after setup. See [ECS benchmark](../packages/ecs/bench/README.md) for controlled baseline. This is not yet a full game-frame or scheduler benchmark.
- [#16 Scheduler](https://github.com/RicardoMilos7/Sprout/issues/16): access graph, ordering sets, cycle diagnostics, deterministic phase execution on persistent jobs, owner-thread publication; stress/sanitizer qualification ongoing. [#17 Changes/hierarchy](https://github.com/RicardoMilos7/Sprout/issues/17): iterative generational tree, 6,000-depth test; journals/deferred buffers/observers in progress.
- [#18 App](https://github.com/RicardoMilos7/Sprout/issues/18): headless plugins and fixed/variable state lifecycle wired to actual typed schedule; deterministic replay example.
- [#19 Reflection](https://github.com/RicardoMilos7/Sprout/issues/19): package annotation/derive, stable schema IDs, migration, strict bounded JSON, unit-enum choices, validated locked native/browser demo; component command integration ongoing.
- [#20 Commands](https://github.com/RicardoMilos7/Sprout/issues/20): deterministic typed scene edit API, undo/redo and bounded canonical snapshots. [#21 CLI](https://github.com/RicardoMilos7/Sprout/issues/21) integration underway.
- [M1 tracker #10](https://github.com/RicardoMilos7/Sprout/issues/10): ECS budget demonstrated on reference CPU; native dispatch no longer allocates; sanitizer runs on the current pin remain open. No playable engine claim.

## M1 verification follow-ups

- The final scheduler stress suite passed 15/15 each in Debug, Release, actual ASan+UBSan (local LSan disabled due host ptrace), and TSan. Inline dispatch: exactly 16 requests/529 bytes for 1 and 1,000 frames. Native dispatch allocated at that pin; it no longer does (see the entry above). Native jobs 12/12 tested and small-wave two-worker concurrency regression fixed. The final heavy-job example had 14.024 ms serial vs 8.285 ms four-worker median on one shared Linux host; tiny jobs are faster inline.
- ECS after hierarchy/events work: 19/19 Linux Debug/Release, actual ASan+UBSan and browser-Wasm Release; same-host benchmark p50/p99 0.381/0.668 ms. Full app replay: 8/8 tests, 10,000 scheduled frames add zero heap calls/bytes. Browser serial implementations tested with actual Wasm/Node.
- CLI/scene commands: 17/17 native Debug/Release; actual executable install, scaffold, build, run, test, typed component queries/edits and structured failures passed. `sprout import` and `sprout export` report unsupported until applicable milestones. Scene materialization/capture: 4/4 both profiles, validated fresh ECS world (stable authored IDs retained, stale live handles rejected). See [agent skill](../skills/sprout/SKILL.md).

## M2 — first game and rendering (in progress)

- [#24 Window](https://github.com/RicardoMilos7/Sprout/issues/24): actual public native Window/Device/Surface ownership; resize/minimize/recovery and bounded waits; four lifecycle tests passed both profiles. Complete two-window program linked Linux; cross objects for Windows x64/ARM64 and Apple Silicon. Real Xvfb/native display checks are in CI, hardware checks pending.
- [#25 Input](https://github.com/RicardoMilos7/Sprout/issues/25): bounded rebindable actions, keyboard/mouse/touch/gamepad, deterministic edges/focus/lifecycle. 11/11 native Debug/Release, ASan+UBSan and actual browser Wasm tests; 5,000-event model and zero additional heap allocations over 1,000 warmed frames.
- [#26 Render](https://github.com/RicardoMilos7/Sprout/issues/26): real shared render DAG, leased targets, shader reload rollback, GPU timing query, pixel camera, atlas sprites, tiles and particles. Real software Vulkan exact-pixel checks passed. In same-output 100k distinct visible color-changing sprites, median across three paired trials: prep **3.588→0.442 ms**, completion-fenced p50 **83.106→42.600 ms**, p99 **365.332→219.205 ms**, upload **6.4→0.4 MB/frame**, peak RSS **184,296→121,216 KiB**. See [measurements](../games/sprites-demo/README.md) and [raw trials](../games/sprites-demo/benchmarks/lavapipe-linux.json). This software adapter still misses 16.7ms; physical GPU 60 FPS gate remains open.
- [#27 Assets](https://github.com/RicardoMilos7/Sprout/issues/27): stable sidecars/content hash, bounded import, worker/cache/atomic dependency reload, refcount/pin eviction, verified packs, typed media; optional PNG/WAV/GLB adapters and fixtures under verification. No large generated assets committed.
- [#28 Pong](https://github.com/RicardoMilos7/Sprout/issues/28): complete public-package desktop code with two-player keys, scored 487-tick deterministic golden replay and original palette. Native Debug/Release headless tests, actual browser replay, sanitizer, 10k seeded fuzz inputs, actual installed CLI and real GPU offscreen checks. [Actual frame](../games/pong-desktop/docs/rally-487.png), [run commands](../games/pong-desktop/README.md). Visible window/physical player acceptance not yet established; hosted virtual display smoke configured.

## M3 — unblocked early work while physical gates remain open

- [#30 Physics](https://github.com/RicardoMilos7/Sprout/issues/30): native Jolt 2D production wrapper in progress, based on the verified M0 pin.
- [#31 Audio](https://github.com/RicardoMilos7/Sprout/issues/31): real bounded stereo bus/voice/stream mixer with native callback/refill and offline PCM oracle. Explicit Null backend exercised; physical audible playback pending; real native allocation gate in progress.
- [#32 Game UI](https://github.com/RicardoMilos7/Sprout/issues/32): reusable layout/focus/action layer underway.
- [#33 Platformer](https://github.com/RicardoMilos7/Sprout/issues/33): original Pea Steps map and bounded solid span importer, integrating public physics/audio/UI/renderer; not yet a playable milestone.

## M4–M9 — unblocked engine subsystems (in progress on Carrot `main` `857d02a0e024`)

All suites below verified on `x86_64-pc-windows-msvc` (`carrot 0.12.1 dev`, commit `857d02a0e024`, LLVM `23.1.7`) with `carrot fmt --workspace --check`, `carrot check . --workspace --all-targets --locked`, `carrot lint --deny-warnings` (0 warnings), `python scripts/unsafe_inventory.py`, and Debug + Release tests:

- [#35 Script ABI](https://github.com/RicardoMilos7/Sprout/issues/35) (closed) / [#36 Hot reload](https://github.com/RicardoMilos7/Sprout/issues/36): `packages/script_abi` (`sprout_script_abi`) — plain `: C` ABI v1 records with compile-time layout assertions, zero-`unsafe` `ScriptBehavior` facade shared by `StaticHost<T>` (zero `std.dylib` for static release/non-dylib builds) and desktop `TransactionalHost` / `DynamicLibraryHandle`, field-named migration (`migrate_state`), teardown guards, and rollback on ABI/migration failures. **10/10 Debug & Release**; 11 audited `// SAFETY:` blocks in `host.ct`, 0 elsewhere.
- [#40 Remote RPC/MCP](https://github.com/RicardoMilos7/Sprout/issues/40): `packages/remote` (`sprout_remote`) + `cli` (`sprout remote`) — off-by-default loopback-only JSON-RPC 2.0 + MCP (`initialize`, `tools/list`, `tools/call`) server over `sprout_commands.Session`, constant-time token verification, strict project-root path containment, reflected schemas, isolated play/pause/step/input/logs/profiler/screenshot sessions, and CLI batch/stdin dispatch. **7/7 remote + 6/6 CLI Debug & Release**; 0 `unsafe`.
- [#38 Editor workspace](https://github.com/RicardoMilos7/Sprout/issues/38): `editor` (`sprout_editor`) — shared headless `EditorModel`, dockable layout persistence (`DockLayout`), command palette registry (`CommandPalette`), prefab override/diff/revert layer (`PrefabInstance`), autosave & play-process crash recovery journal (`RecoveryJournal`), and cancelable background task queue (`TaskQueue`). **7/7 Debug & Release**; 0 `unsafe`.
- [#42 3D Stage A](https://github.com/RicardoMilos7/Sprout/issues/42): `packages/render3d` (`sprout_render3d`) — camera/frustum/mesh upload plus validated `PbrMaterial` (48B std430), `DirectionalLight`/`PointLight`/`SpotLight`, `SkyEnvironment`, PSSM `CascadeConfig` splits, budgeted `LightRig`, frustum-culled instanced `RenderQueue` with back-to-front transparent sorting and per-instance motion-vector transforms, HDR/ACES/Reinhard/Neutral tone mapping, and `STAGE_A_WGSL`. **18/18 Debug & Release**; 0 `unsafe`.
- [#46 Animation](https://github.com/RicardoMilos7/Sprout/issues/46): `packages/animation` (`sprout_animation`) — `O(log n)` curves/tweens (`Step`, `Linear`, `CubicHermite`, `f64`-intermediate quaternion slerp/nlerp), sprite clips, boundary-exact multi-loop timeline events, skeletal FK + inverse-bind/skinning matrices, subtree `LayerMask`, additive blending, `RetargetMap`, `MorphWeights`, `BlendSpace1D`, wrap-continuous root motion, analytical `f64` 2-bone IK, and cross-fade `AnimStateMachine` with interruption modes. **19/19 Debug & Release**; 0 `unsafe`.
- [#47 Navigation](https://github.com/RicardoMilos7/Sprout/issues/47) (closed): `packages/nav` (`sprout_nav`) — maximal convex rectangle merging, custom polygon auto-linking, `O(1)` grid lookup, Amanatides-Woo `f64` raycasting, dynamic obstacle patching, binary-heap A* + degeneracy-guarded funnel smoothing + clearance nudging, synchronous deterministic crowd steering with right-hand deadlock avoidance and anti-tunneling substepping, stuck/repath tracking, and debug overlay segments. **21/21 Debug & Release**; 0 `unsafe`.
- [#58 Networking](https://github.com/RicardoMilos7/Sprout/issues/58): `packages/net` (`sprout_net`) — bounded untrusted 16B packet framing + `BitWriter`/`BitReader`, 3-way anti-spoofing cookie handshake, RFC 6298 RTT/congestion control, reliable-ordered/unreliable channels, bit-packed ZigZag+LEB128 delta compression (>25× reduction), interest filtering, snapshot interpolation, anti-cheat-clamped lag-compensation rewind, client prediction/reconciliation, and deterministic `NetworkSimulator`/`BidirectionalLink` (2,000-case fuzz + 150 ms/5% loss + harsh mobile stress). **15/15 Debug & Release**; 0 `unsafe`.
- [#53](https://github.com/RicardoMilos7/Sprout/issues/53) / [#55](https://github.com/RicardoMilos7/Sprout/issues/55) / [#56](https://github.com/RicardoMilos7/Sprout/issues/56) World streaming, budgets & LOD: `packages/streaming` (`sprout_streaming`) — millimeter-accurate `WorldPos` at 500+ km, hysteresis + predictive prefetch + proxy cell streaming with persistent ID survival across 500-step traversal/teleports, per-platform 5-category `ResidencyManager` with quality downgrade before LRU eviction and pinned/in-flight protection, and `f64` SSE LOD with hysteresis & smooth crossfade. **19/19 Debug & Release**; 0 `unsafe`.
- [#85 AI](https://github.com/RicardoMilos7/Sprout/issues/85): `packages/ai` (`sprout_ai`) — typed `Blackboard`, arena-backed `BehaviorTree` with visual `BtDebugTrace`, `UtilityBrain` with viability-gated inertia, sight/hearing/damage `PerceptionAgent` with memory decay, `SquadCoordinator` roles & exclusive cover reservations, and starvation-free `TimeSlicedAiScheduler` verified on 100 agents. **13/13 Debug & Release**; 0 `unsafe`.
- [#64 Sequencer](https://github.com/RicardoMilos7/Sprout/issues/64) (closed): `packages/sequencer` (`sprout_sequencer`) — versioned canonical JSON multi-track timeline (`Camera`, `Animation`, `Subtitle`, `Audio`, `Effect`, `Event`, nested `SubSequence` with cycle/depth validation), deterministic `SequencerPlayer` (`advance`, `scrub`, `skip_to_end` essential events), headless `FrameExportPlan`, and atomic undo/redo `SequencerEditor`. **12/12 Debug & Release**; 0 `unsafe`.
- [#65 Procgen](https://github.com/RicardoMilos7/Sprout/issues/65) (closed): `packages/procgen` (`sprout_procgen`) — deterministic SplitMix64/FBM DAG `ProcGraph` (terrain, height clamp/blend, 4-connected BSP dungeons, A* roads, building lots, spatial-hash prop scatter), FNV-1a/64 `content_hash()`, runtime eval budget, and undoable `HandEditLayer` preserving hand edits across seed/region regeneration. **18/18 Debug & Release**; 0 `unsafe`.
- [#70 Crash reports](https://github.com/RicardoMilos7/Sprout/issues/70) (closed) / [#71 Opt-in telemetry](https://github.com/RicardoMilos7/Sprout/issues/71) (closed): `packages/diagnostics` (`sprout_diagnostics`) — deterministic PII/path/email/IP redaction & audit validator, local-first symbolized `CrashStore` with bounded log ring & retention, and default-off `TelemetryClient` with pre-consent JSON preview, developer-configured endpoint, immediate withdrawal purge, and offline bounded queue. **9/9 Debug & Release**; 0 `unsafe`.
- [#68 Accessibility](https://github.com/RicardoMilos7/Sprout/issues/68) (closed): `packages/accessibility` (`sprout_accessibility`) — IEC 61966-2-1 sRGB↔linear, Viénot-Brettel-Mollon Daltonization (neutral-gray `<= 8e-6`), WCAG 2.1 contrast ratios, photosensitivity `FlashLimiter`, `Hold`/`Toggle`/`StickyHold` input assist with atomic remap conflict detection, prioritized directional captions with 2.0× reflow, and keyboard-only `A11yTree` with modal focus trapping & reachability audit. **26/26 Debug & Release**; 0 `unsafe`.
- [#86 Vehicles](https://github.com/RicardoMilos7/Sprout/issues/86) (closed): `packages/vehicles` (`sprout_vehicles`) — validated suspension, Pacejka-inspired friction-circle tires, multi-gear auto-shift drivetrain, Ackermann wheeled vehicle simulation over pluggable `TerrainSurface` (`>= 120 Hz` substepping, reproducible full driving course), plus `BuoyancyBoat` and `FixedWingAircraft` extensions. **12/12 Debug & Release**; 0 `unsafe`.
- [#93 Signed patching](https://github.com/RicardoMilos7/Sprout/issues/93) (closed): `packages/patching` (`sprout_patching`) — Ed25519 manifest signing/verification & SHA-256 chunk verification via official `crypto`, block-matching chunked delta builder/applier, resumable JSON checkpoints with signature/chunk re-verification, atomic staging/commit, and rollback recovery (zero committed keys). **8/8 Debug & Release**; 0 `unsafe`.
- [#80 VFX graphs](https://github.com/RicardoMilos7/Sprout/issues/80) (closed): `packages/vfx` (`sprout_vfx`) — authorable VFX graphs (emitters, forces, plane collision, ribbons, volumetric smoke config + design note), strict global & per-effect particle/memory budgets verified under 25 overlapping effects, deterministic SplitMix64 CPU simulator, std430 64-byte GPU packing, and `VFX_COMPUTE_WGSL`/`VFX_RENDER_WGSL`. **12/12 Debug & Release**; 0 `unsafe`.
- [#83 Adaptive audio](https://github.com/RicardoMilos7/Sprout/issues/83) (closed): `packages/acoustics` (`sprout_acoustics`) — beat/bar-quantized `AdaptiveMusicDirector` with equal-power crossfades, occlusion vs obstruction filtering, priority-tiered overlapping `ReverbZone` blending, fixed-capacity `VoicePriorityPool` with streaming budgets/metrics, and frame-synchronized multilingual `DialogueDirector`. **13/13 Debug & Release**; 0 `unsafe`.
- [#92 Localization](https://github.com/RicardoMilos7/Sprout/issues/92) (closed) / [#94 Multilingual DLC](https://github.com/RicardoMilos7/Sprout/issues/94) (closed): `packages/l10n` (`sprout_l10n`) — integrates official `i18n` (`Locale`, `plural_category`, `Bundle`, `Catalog`, FTL bridging), RTL/CJK script & font fallback chains, translator JSON round-trip, pre-ship missing/placeholder/overflow audit, per-language `VoiceBank` fallback, and Ed25519-signed versioned `DlcManager` mount/reload/unmount. **7/7 Debug & Release**; 0 `unsafe`.
- [#82 World simulation](https://github.com/RicardoMilos7/Sprout/issues/82) (closed): `packages/world_sim` (`sprout_world_sim`) — multi-wave Gerstner `WaterField` + 5-point Archimedes `FloatingBody` buoyancy, spring-pendulum `VegetationField` wind + actor trample recovery, smoothstep seasonal `WeatherController` (wetness/snow accumulation & melt), and bounded `DestructionWorld` enforcing `max_shards` across 50 simultaneous fractures. **15/15 Debug & Release**; 0 `unsafe`.
- [#89 Build cache](https://github.com/RicardoMilos7/Sprout/issues/89) (closed): `packages/build_cache` (`sprout_build_cache`) — domain-separated SHA-256 `CookAction` keys via official `crypto`, verified local/shared LRU `MemoryCacheStore` with corrupt-entry eviction & recomputation, and authenticated `BuildCoordinator` with automatic graceful local fallback when remote workers are disabled, unauthorized, offline, or return corrupt output. **10/10 Debug & Release**; 0 `unsafe`.
- [#90 Automated playtesting](https://github.com/RicardoMilos7/Sprout/issues/90) (closed): `packages/playtest` (`sprout_playtest`) — scripted/seeded/replay bots driving real authenticated `sprout_remote.RemoteServer` via `RemoteBotTarget`, crash/stuck/memory-growth/frame-spike `AnomalyDetector`, canonical JSON `FailureArtifact` preservation & exact-frame `replay_failure`, and `NightlyReport`. **7/7 Debug & Release**; 0 `unsafe`.
- [#63 Semantic VCS merge](https://github.com/RicardoMilos7/Sprout/issues/63) (closed) / [#66 Live debugging](https://github.com/RicardoMilos7/Sprout/issues/66) (closed): `packages/devtools` (`sprout_devtools`) — recursive object/property & keyed-entity 3-way semantic JSON merge with conflict resolution, `AssetLockTable`, unconfirmed-discard guard, and release-disabled authenticated `LiveDebugSession` with component watchpoints, auto-pause, bounded `FrameRewindBuffer`, and GPU frame receipts. **11/11 Debug & Release**; 0 `unsafe`.
- [#87 Ragdoll blending](https://github.com/RicardoMilos7/Sprout/issues/87) (closed): `packages/ragdoll` (`sprout_ragdoll`) — substepped PBD articulated ragdoll with swing/twist cone limits, ground collision/sleeping, seamless `Animated` ↔ `HitReaction` ↔ `FullRagdoll` ↔ `Recovering` de Casteljau blending over `sprout_animation.SkeletonPose`, and deterministic supine/prone get-up orientation detection. **8/8 Debug & Release**; 0 `unsafe`.
- [#73](https://github.com/RicardoMilos7/Sprout/issues/73) / [#74](https://github.com/RicardoMilos7/Sprout/issues/74) / [#76](https://github.com/RicardoMilos7/Sprout/issues/76) / [#77](https://github.com/RicardoMilos7/Sprout/issues/77) / [#78](https://github.com/RicardoMilos7/Sprout/issues/78) Advanced rendering: `packages/render_advanced` (`sprout_render_advanced`) — 12-bucket SAH BVH ray tracer (oracle-verified on 260 tris / 500 rays) with capability-gated fallback, Halton jitter + YCoCg variance-clipped TAA/TSR + dynamic resolution hysteresis + PSNR/MSE metrics, Morton-sorted 64v/124t meshlets + normal-cone backface culling + crack-free DAG LOD (games use `packages/clusters`), and Ramamoorthi-Hanrahan L2 SH `ProbeGrid` GI + design notes. **17/17 Debug & Release**; 0 `unsafe`.
- [#69 Game templates](https://github.com/RicardoMilos7/Sprout/issues/69) (closed): `packages/templates` (`sprout_templates`) — six licensed (`MIT OR Apache-2.0`, 100% original procedural assets), deterministic, tested game templates (`Platformer`, `TopDown`, `FirstPerson`, `ThirdPerson`, `Puzzle2d`, and 2-player `sprout_net` `Multiplayer` verified under 150 ms latency & 5% loss). **7/7 Debug & Release**; 0 `unsafe`.
- [#81 Expressive characters](https://github.com/RicardoMilos7/Sprout/issues/81) (closed): `packages/characters` (`sprout_characters`) — facial FACS rig & critically-damped audio formant lip-sync, Verlet/PBD hair (`Strands`→`Cards`→`Static`) & cloth with body collision, skin SSS & eye gaze/blink, and `CharacterLodController` enforcing global vertex/bone/hair/cloth budgets across 50–60 character crowds. **11/11 Debug & Release**; 0 `unsafe`.
- [#43 3D physics & character controller](https://github.com/RicardoMilos7/Sprout/issues/43): `packages/physics3d` (`sprout_physics3d`) — portable zero-`unsafe` generational 3D rigid-body world (sphere/box/capsule narrowphase, swept CCD anti-tunneling, distance/spring/fixed joints, canonically ordered triggers, ray/sphere/overlap casts), slope-aware `CharacterController3d` (walkable climb, steep slide, step-up ledge, wall slide), and 1,000-active-body determinism test. **13/13 Debug & Release**; 0 `unsafe`.
- [#44 3D authoring & third-person demo](https://github.com/RicardoMilos7/Sprout/issues/44) (closed): `packages/editor3d` (`sprout_editor3d`) — 3D editor camera (fly/orbit/pan/focus/ortho/split layouts), gizmo transforms & grid/angle/surface/vertex snapping, ray picking & frustum box selection, undoable blockout/terrain/scatter `Editor3dSession` with canonical JSON round-trip, and full replayable `ThirdPersonDemo` integrating `sprout_physics3d` + `sprout_render3d` with bit-exact FNV-1a replay parity. **8/8 Debug & Release**; 0 `unsafe`.
- [#54 Asset streaming queues](https://github.com/RicardoMilos7/Sprout/issues/54) (closed): `packages/asset_stream` (`sprout_asset_stream`) — dependency-aware prioritized streaming queue (`Texture`/`Mesh`/`Animation`/`Audio`) with transitive priority promotion, strict concurrency & per-frame upload caps, fallback proxy serving for late reads, SHA-256 corrupt-chunk rejection, cancellation, deterministic residency release, and streaming design note. **7/7 Debug & Release**; 0 `unsafe`. Also updated [skills/sprout/SKILL.md](../skills/sprout/SKILL.md) and refined `packages/ecs` with atomic `spawn_batch`/`spawn_range`, stack-safe 6,000-depth `collect_ancestors`/`collect_descendants`, and zero-alloc `despawn_subtree` (**27/27 Debug & Release**, 0 new `unsafe`).
- [#48 Shader/material & anim graphs](https://github.com/RicardoMilos7/Sprout/issues/48) (closed): `packages/shader_graph` (`sprout_shader_graph`) — typed shader/material DAG with forward+backward type inference, Kahn topological WGSL fragment codegen, atomic undoable `ShaderGraphEditor` + `AnimGraphEditor` with canonical JSON round-trip. **6/6 Debug & Release**; 0 `unsafe`.
- [#58 Networking auth & RPC](https://github.com/RicardoMilos7/Sprout/issues/58): upgraded `packages/net` (`sprout_net`) with domain-separated HMAC-SHA256 `PacketAuthenticator`, 64-packet sliding `ReplayWindow`, and typed `RpcRegistry` with direction/type enforcement (**22/22 Debug & Release**; 0 `unsafe`).
- [#95 Headless agent E2E verification](https://github.com/RicardoMilos7/Sprout/issues/95): `games/agent-e2e` (`sprout_agent_e2e`) — executable end-to-end verification combining `sprout_remote` MCP + `sprout_level2d`, `sprout_editor3d` third-person playthrough (checksum `9179533932551682648`), `sprout_playtest` planted stuck/crash bug detection & fix replay, and Ed25519-signed `sprout_patching` delta update + `sprout_l10n` Spanish DLC mount (**4/4 Debug & Release + runnable `carrot run --release`**; 0 `unsafe`).

## Exclusive inserts and presentation clocks (#200)

`carrot test packages/game --locked "exclusive give"` checks immediate transitive
requirements, replacement, stale targets and deliberately raw ECS insertion.
`carrot test packages/player --locked "linked particles" "native player camera"`
uses the linked player path with 2D and 3D emitters at 0×, 1× and 2×, and
checks both smoothed cameras while the gameplay clock is stopped. On Linux
x86-64 at compiler `21d84931de7f`, the Game check passed and both native
Player tests passed. These are CPU-side presentation tests, not physical
display measurements.

## Resource change windows (#198)

The linked realm demo uses explicit edits to cached rows rather than scanning
its 10,000 provinces after every system. World prints `Resource comparisons:
count · time` from the sampled frame's `Insight.resource_comparison`; Stage
resets the count and nanoseconds at the start of each frame, and unused or
read-only `ResMut` parameters add neither a sample nor time. `Stage.inspect()`
and `Stage.inspect_world()` both carry that sample, and a game report keeps it
across JSON (`packages/editor_play/src/game_link.ct`). The mounted World widget
test in `editor/desktop/src/resource_ui_tests.ct` checks microsecond, zero and
millisecond captions and their removal when no frame has been sampled.

Existing native Linux x86-64 regressions on compiler `21d84931de7f`:
`carrot test packages/game --locked "ten unused" "tracked rows" "real writes"
"1024 mutable"` passed four tests; unused and shared-only mutable parameters
produced exactly zero resource comparisons. The new focused regressions pass on
the exact pinned compiler `46770beb526b`:

```sh
carrot test packages/game --locked "changed() follows" "ten unused" "1024 mutable" "a view gives pictures"
carrot test editor/desktop --locked "World shows resource comparison"
carrot test packages/editor_play --locked "report keeps the sampled frame"
```

Recorded exact-pin results: `packages/game` 4/4, `editor/desktop` 1/1 and
`packages/editor_play` 1/1.

`changed()` still means the final value differs from the previous value: a
`write()` returning the same value, a write changed and reverted within one
call, and an unused or read-only mutable parameter all leave later
`Res`/`ResMut.changed()` false. A mutable `write()` costs one final comparison
per call (three for the loan/same/revert systems; four on the frame with a real
edit), while systems that never call `write()` cost zero.

Local benchmark recipe (same compiler, profile and machine for both sides):

```sh
git rev-parse HEAD
carrot --version
carrot run packages/game --example resource_cost --locked --release -j1
```

Compiler `21d84931de7f`, Linux x86-64 cloud host, 10 systems and 10,000 rows,
61 measured frames per case:

| Path | Median frame | p95 frame | Comparisons/frame |
| --- | ---: | ---: | ---: |
| Mutable parameter unused | 3.064 µs | 3.295 µs | 0 |
| Mutable parameter read only | 3.175 µs | 3.355 µs | 0 |
| Explicit eager mutable loan, emulating old behavior | 5.792 ms | 8.741 ms | 10 |
| One edited row, full-resource keys | 5.647 ms | 8.650 ms | 10 |
| One edited row, incremental keys | 6.821 µs | 7.270 µs | 10 |

This is a focused in-process Stage workload: the same systems, row count and
frame path, not a graphics measurement or a claim about unsupported targets.
The remaining gate is a reference-PC receipt; no reference-PC number is claimed
here, and the existing local figures are attributed to their compiler and host
above.

## Installed engine archives (#170)

The Studio packager seeds ordinary Carrot `.ctlib`, `.code` and native archives
for the SDK's own host triple and dev/release profiles, after the final
compiler signature or relocation changes its identity. The read-only
`toolchain/bin/lib/carrot/sprout-archives.json` receipt names the engine and
compiler commits, compiler hash, LLVM version, host target, profiles, default
build flags, sizes and SHA-256 digests. Staging also records the portable engine
mirror and original notices under `licenses/sources.json`. The no-compiler
tests in `packaging/studio` cover invalid receipts (wrong commit, compiler pin,
target, profile and flags), seed filtering and hashing, portable-engine/notice
staging, host-only archive targets, and `check_install.py` empty-cache archive
consumption, source-only rejection and source behavior comparison.

The Linux receipts in [studio evidence](../packaging/studio/evidence/) were
recorded with compiler `21d84931de7f`: a 20-archive Mover cold build took
1.600s versus 20.102s from source, and a same-size damaged archive was rebuilt
from source in 12.354s versus 1.168s healthy with identical two-frame output.
The branch pin has since moved to `46770beb526b`, so these are not current-pin
receipts; hosted Linux/macOS/Windows package, reuse, fallback and cold-budget
gates remain pending. On this host the packaging Python unit suite passed
51 tests with 2 skipped, the whole-world benchmark gate tests passed 5/5, and
export notice/export tests passed 5/5; the packaging unit suite now runs on
every Desktop debug matrix job.

## Simulation-scale worlds (#156)

`Commands.spawn_data` creates named simulation entities that do not enter
window frame deltas until they gain a transform. Hierarchical rendering
only composes chains with pictured descendants; the World inspector caches
its stable ID index across repeated page requests. Search for an exact
component type (including sparse types) or enter `name:substring` for
case-insensitive object names. A name-only edit invalidates name results;
unrelated payload writes do not. Scene, prefab and save-slot content share
a 300,000-entity cap. Typical games keep their 16,384 live default; call
`App.set_entity_capacity` before starting a larger simulation.

```sh
carrot test packages/game --locked -j1 "transformless entities stay" "world browser pages" "world name searches"
```

All three native tests passed on Linux x86-64 at compiler `21d84931de7f`.
They exercise render deltas, an invisible ancestor, dense and sparse component
filters, a paged Unicode name search and invalidation after an in-place rename,
and a real Stage save/restore.

```sh
carrot run packages/game --example whole_world --locked --release -j1
carrot run packages/game_scene --example large_scene --locked --release -j1
python benches/whole_world.py --out .sprout/whole-world.json
```

The scheduler example runs a fixed typed query over 300,000 transformless
provinces and exercises a reverse relation with 4,096 live sources. A single
Linux x86-64 Release process at the pinned compiler measured 61 samples per
operation: fixed-system median/p99 **1.499/1.562 ms**, frame publication
**4.376/44.255 µs**, cached World page **33.550/63.975 µs**, and reverse
relations **7.261/13.240 µs**. RSS grew by 60,424,192 bytes from before Stage
creation to the first live frame, about **201.4 bytes/entity** for this
workload. Those figures are not a reference-PC or renderer claim. The
workflow compares three alternating same-machine pairs when the base uses
the same workload and compiler, reporting repeated slowdowns above 10%. Its
Python tests exercise `main()` end to end with mocked builds: a reproducible
slowdown writes the report and exits nonzero with the offending metric, while
exactly 10% and faster runs pass. The workflow also writes a summary of
measurements and regressions to the job summary and uploads the JSON report
even when the benchmark step fails.

Hosted on Ubuntu at `ad09f0d535b6`, revision a83938f
([run 53163200993](https://github.com/RicardoMilos7/Sprout/actions/runs/53163200993)): the
300,000-object scene parsed in 481 ms, projected in 156 ms and started in 115 ms, 300,001 was
refused, a fixed tick took 0.97 ms at the median and an entity 200 bytes. An earlier push
([run 53077707297](https://github.com/RicardoMilos7/Sprout/actions/runs/53077707297)) compared
three pairs of builds before and after, and found no slowdown above 10%.

The authored fixture read and mounted all **300,000** objects at the same
compiler, profile and host. Its 26,700,069-byte scene took **971 ms** to parse,
**176 ms** to project and **189 ms** to start the real Stage. The revisited
last World page took **40.6 µs**. A 300,001-entity input was rejected with
the explicit scene-cap diagnostic.

The independent [campaign save/reload gate](../packages/save_io/README.md)
(#165) saved and reloaded all 300,000 rows on the same host and compiler.
Its 3,880,236-byte slot matched digest `2076524115594857955`: a clean
freeze took 14.7 µs, one dirty page refresh plus worker submission took
868.8 µs, publication took 717.9 ms, and full reload and verification took
2.308 s. These are Linux x86-64 Release receipts, not physical-device or
cross-platform timings.

## Simulation off the drawing thread (#157)

`sprout_jobs.FrameLane` (also available from `sprout_game`) builds the live
Stage in its owning actor. The presentation side submits owned controls and
polls completed receipts while retaining the last finished state. A second
submission is rejected without consuming the caller's input; a worker
never writes into the renderer's copy. `TickWork` uses that mailbox to
publish a long calculation at an explicitly named fixed tick, not earlier
on a fast machine or later on a slow one.

```sh
carrot test packages/jobs --locked -j1
carrot test packages/jobs --locked -j1 --sanitize thread "inline simulation" "presentation polling"
carrot run packages/game --example off_drawing --locked -j1
```

All 21 jobs tests passed on Linux x86-64 at compiler `21d84931de7f`, and the
two original mailbox regressions passed under ThreadSanitizer. Browser-target Wasm under Node matched both the expected inline mailbox
result 18 and the named-tick result 9. The real Stage smoke on this host took **100.921 ms** to compute once
(0.717 ms queued), while the owner completed 1,000 nonblocking polls in
**0.490 ms** without changing the last committed logical state. It then
received the new transform exactly once. This measures a headless CPU
path, not display latency. (Ordinary systems that share no data have since
been made to run at the same time; see the end of this section.)

Normal native exports use the background Stage owner. While it runs, input
edges are retained until a job is accepted, the existing last frame is
available to draw, and the window keeps processing input and smoothing.
Startup waits before opening the window; restart never blocks its loop.
The factory passed to `run_exported` owns transferable startup inputs;
it constructs the live game on the simulation worker, not before entering
it. Fixed-frame export checks retain the old synchronous path for exact output
unless given `--background-sim`. To inspect the asynchronous export path
and its last worker receipt, run a native export as follows:

```sh
./YourGame --frames 120 --software --background-sim
carrot test packages/player --locked -j1 "linked native player keeps presenting"
```

On integrated revision `d1876be` with that pin, the five focused Linux
Player tests passed: linked 100 ms background Stage, linked step/restart,
teardown, particle rates and real-time camera smoothing. The disposable
test checkout omitted unrelated Player tests to fit compiler memory; the
tested source and fixtures were unchanged. The new stall test observed ten
host turns on the last completed frame and then received the moved object
only after the worker completed. Physical input-to-screen timings still
require a real desktop.

The World → Cost inspector reports the last frame's simulation-owner wait
for parallel worker batches and the actual worker lanes that executed each
system. Profiles do not take part in simulation state or hashes.
The native exact-pin Game tests verified two independently active workers,
serial/parallel replay parity and zero additional warmed heap requests.
All three mailbox and named-tick checks also passed under ThreadSanitizer.

For parallel work within a normal system, `OrderedWork` lets the owner
project a typed query and read-only resources, then apply command, event
and reduction results in submission order. It does not expose a borrowed
world to a worker. The exact native example ran over 321 rows with 0, 1, 2
and 4 configured workers. Each run matched the independent first-tick
ledger and produced an identical complete Stage save. The ordered-work
regressions also passed TSan, including the transfer of owned lists and
strings rather than Copy values. The actual browser Wasm fallback produced
the expected ordered-slot receipt `91625`. Jobs source checks passed for
Windows x64, Apple Silicon macOS and WASI; those are not native timings.

```sh
carrot run packages/game --example ordered_query --locked -j1
```

Ordinary systems that share no data run at the same time, each recording its
logs, event positions and lent values for itself until they are added to the
game in schedule order. On Windows x86-64 (Ryzen 7 5800X3D), the `sprout_game`
tests compare the saves and logs of 30 ticks of a game with queries, events,
locals, commands, change filters and observers on 1, 2 and 8 threads, and of a
game with run conditions on 1 and 8.

```sh
carrot test packages/game "parallel" --locked
carrot run packages/game --example parallel_systems --locked --release
```

## Evidence conventions

Report the precise commands, compiler identity and target, debug/release profile, test totals, and any unverified platforms. Keep measurements separate from performance goals.

### Model animation layers (#180)

A named subtree of a real imported rig can now play an independently timed
second clip without replacing its base pose or base morphs. Studio picks
clips and unique joint names from the model. The same pose (including every
layer input) remains eligible for exact shared GPU skinning. The exact
21d84931de7f/LLVM 23.1.9 native Linux Sapling fixture passed the layered
Hop/Wave and named-bone transform test (one selected, zero failures). Game
clock and grouped Player source tests are also checked separately. Automatic
root-motion-to-controller and authored state graphs remain separate
acceptance work. The character API now includes
world-space named two-bone aiming (the imported Sapling tip reaches the
translated target and its attached hat follows), plus an explicit signed
multi-loop root displacement and in-place visual pose API. Model3D now exposes named world-space aims as fields in Studio and via
`aim_limb` in systems; the room's Sapling layers its Wave and aims toward
the nearby walker. Rendering and picking share the owner basis, and
arbitrary aimed poses get a conservative palette/morph envelope rather than
the sampled clip-only envelope. Ordinary un-aimed models keep shared GPU
streams. A rigid carried GLB now follows a uniquely named bone via Model3D.attach(model, bone, local_offset, scale), with matching render/pick matrices and a Studio bone picker. The ordinary model path has no additional draw allocation; the opted-in prop uses shared mesh/material buffers and updates its matrix without reupload. An unknown bone or animated prop model is ignored; the collider stays with the owner. Native attachment receipt pending. Root motion has not yet been wired to controller movement. The native
Linux exact-pin animation limb, root-delta and imported named-limb tests
passed. Player scene WAV streaming also passed the selected long-WAV test
on the same pin; compressed-stream and persistent playback cursors remain
separate work.

### December 31: upstream-first migration

Carrot [PR #2335](https://github.com/RicardoMilos7/carrot/pull/2335) is open
with 43 issue closure references. This development branch is using its exact
unmerged compiler source pin 46770beb526b; it is not a new Carrot release.
Native importer 33/33 plus the two focused SMH5/independent-UV tests, full
audio 41/41, actual linked Player audio 5/5, parallel-resource native 3/3,
Player Driver tables 10/10 and weighted multilingual 1/1 passed. Full Stage
Chromium save/load and both secure WebTransport and WSS against the same
native UDP authority passed. The H3 provider handled real 32- and 48-session
local Chromium fleets; the provider's 64-session ceiling remains tracked
upstream. Independent multi-UV GPU references matched actual software
Vulkan and OpenGL pixels, including 4x MSAA.

The authored Market CLI ZIP passed real Chromium and Node. For the distinct
Garden world-2D profile, the actual native exporter payload-builder produced
the startup bytes, and those bytes passed gameplay with the compiled Wasm
and browser host in both runtimes. Full fresh Garden CLI ZIP publication and
playable Jolt-based Hop/Room exports remain separate gates. The same-pin
Realm restore C boundary improved 15.59% in paired ABBA measurements;
whole-edit latency and table opening/sorted-edit budgets remain unmet.

The exact-pin mounted Studio designer drag regression passed; typed
reusable pieces, navigation, probe guides, the mounted trusted child panel
and transactional ABI16 saved-screen refresh have subsequent source-checked
checkpoints and native verification underway. The earlier audio ABI15
native shared-library test is a receipt for that revision, not ABI16.
The headless tool-panel suite passed 8/8. Physical display, controller,
screen-reader, audio device, mobile and cross-computer gates remain outside
the cloud evidence.

See [December 31 integration status](open-issue-integration-2026-12-31.md)
for exact receipts and current limitations, [blocked work](blocked.md) for
new upstream issues #2336–#2345, and [physical-device qualification](device-qualification.md)
for the remaining real hardware procedures.

## January 1 - Other scripts in screens on Windows (#144)

Windows 11, toolchain `ad09f0d535b6`. Rich texts with Chinese, Japanese, Korean, Arabic, Hindi,
Thai and Hebrew, drawn with the face and theme of a game window into a picture by a test that
was not kept, and compared with the text of Windows.

- All the letters are there: none is a box. Lines wrap at the width of their box, Arabic and
  Hebrew run from right to left and stand at the right, and `lines(2)` ends with `…`.
- Wrong: the commas and full stops of Chinese and Japanese sit at the top of the line, and some
  vowel and tone marks of Thai and Hindi stand over another letter or are lost. The causes are
  four faults in Carrot's shaper. With them patched in a copy of its font package the same
  texts match Windows, and the 127 tests of that package pass
  ([carrot#2350](https://github.com/RicardoMilos7/carrot/issues/2350)). The pinned toolchain
  does not have the patch, so #144 stays open.
- Also seen: Thai lines can break inside a word, Hebrew is drawn with the spaced letters of
  Carrot Mono, and `.width()` of an element in a column is not kept, because a column stretches
  what it holds. In a row it is kept.

## January 2 - The shaping of other scripts on Windows is right (#144)

Windows 11, toolchain `840bea164698`. The four texts of carrot#2350 and Hebrew, as plain and as
rich texts of a game window, drawn into a picture by a test that was not kept and compared with
the text of Windows.

- Chinese and Japanese commas and full stops sit on the line, and the vowel and tone marks of Thai
  and Hindi stand where Windows puts them.
- Rich texts wrap at their width in a row, and Hebrew and Arabic stand at the right.
- Hebrew is now drawn with proportional letters.

## January 1 - Long sounds on the reference PC (#179)

Windows 11, toolchain `ad09f0d535b6`, which has the indexed seek of
[carrot#2337](https://github.com/RicardoMilos7/carrot/issues/2337). `packages/audio` 43/43 in
release, among them the test of a blocked disk, the mixing that allocates nothing and the loops
of an hour.

```sh
carrot build packages/audio --example file_stream --release -o file-stream.exe
python packages/audio/bench/check_file_stream.py file-stream.exe --tail
```

| Reaching the last frame of an hour | 8 kHz mono | 48 kHz stereo |
| --- | --- | --- |
| WAV | under 1 ms | under 1 ms |
| MP3 | 17 ms (opening 251 ms) | 54 ms (opening 566 ms) |
| FLAC | 336 ms | 3.1 s |
| Ogg Vorbis | 344 ms | 3.2 s |

- The peak working set was 7.7 to 8.3 MiB for every file and length.
- A test that was not kept played an hour of each format, silence at 48 kHz stereo, through the
  real output device: started 5 s before the end once the place was reached, it ran 20 s, over
  the seam, with no missing frame.
- The seek is on the thread that reads, so it does not stop the frame. A save at the end of an
  hour of FLAC or Ogg Vorbis takes about 3 s until its sound is there.
- At 8 kHz, FFmpeg 9.1 writes an MP3 header that keeps 529 frames of the encoder at the end.
  Carrot reads as many as FFmpeg does; at 44.1 and 48 kHz the length is exact.
- Not tried: a physical disk that is slow, and another output device than the default.

## January 1 - Tools that a game or plugin adds to Studio (#154)

A game or plugin lists tools in `studio/tools.json`: a panel, menu commands, clicks in the
2D and 3D views, and fields in the Inspector and the Data panel, written in Carrot with the
same `Ui` as game screens. Studio builds each as a program of its own, asks it one thing at
a time and makes the answer one step of Undo. See [editor-tools.md](editor-tools.md) and
the sample [`games/lands-demo`](../games/lands-demo).

Run on Windows 11 with toolchain `ad09f0d535b6`: `editor/desktop` 272 passed and 1 ignored
in release, `editor` 60, `cli` 20 and 1 skipped, `packages/export` 21 and 1 skipped,
`packages/studio_tool` 3.

- A full debug run of `editor/desktop` on this PC overflows the stack in 108 tests without
  this change, and in 104 of the same tests with it. Studio has little stack to spare in
  that build; a larger `Studio` struct overflows the tests that now pass.
- Not tried: a tool from a plugin fetched from Git, and the tools on Linux and macOS.
