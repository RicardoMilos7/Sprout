# Sprout: a 2D and 3D game engine in Carrot

Instructions for an implementing agent. The CLI is `sprout` and packages are prefixed `sprout_`.

## 0. Purpose

Two goals, in this order:

1. **Stress Carrot.** Find compiler bugs, missing features, poor diagnostics and slow code, then fix them.
2. **Build a capable engine** with a Bevy-style ECS, a Godot/Unity-style editor and hot-reloaded Carrot scripting.

"AAA" describes the direction of the architecture, not the first release. Depth and working software come before
feature count. A feature exists only when it has a test or a runnable demo.

## 1. Rules for the agent

### 1.0 First actions

1. Create the `sprout` repository workspace if it does not exist. Ask the owner for the GitHub remote if unknown.
2. Copy this file to the project root as `ENGINE.md`, commit and push.
3. Create a GitHub milestone for each of M0 to M19 (section 15), in execution order.
4. Create the development issues under them: small, testable tasks with acceptance criteria and dependencies.
   Detail M0 and M1 fully. Give later milestones one issue per deliverable and split them when they start.
   Search first so re-running this never creates duplicates.
5. Start M0.

### 1.1 Before writing code

- Read `skills/carrot/SKILL.md` in the Carrot repository (`RicardoMilos7/carrot`), then the files in
  `skills/carrot/references/` that match the task. Re-read them when starting a new subsystem.
- Read `AGENTS.md` before changing anything in the Carrot repository. Behavior is defined by `tests/`,
  `spec/grammar.md` and `spec/memory-rules.md`, in that order.
- Never guess an API from Rust experience. Check the docs, `std/src/`, `packages/`, then confirm with `carrot check`.
- Record the Carrot commit and `carrot --version` the engine builds against. Update the pin deliberately.

### 1.2 Code

- Engine code is Carrot, edition 2027.
- Allowed native dependencies: operating system APIs, GPU drivers, and `wgpu-native` through the `gpu` package.
  Anything else needs a written justification in `docs/decisions/`.
- ECS, assets, audio mixing, animation and UI logic are written in Carrot.
- Physics is the approved exception: **Jolt Physics** (C++) through a C wrapper and a safe Carrot binding.
  Pin the versions and keep the license notices. Do not use `box2d`.
- Every `unsafe` block has a comment stating the invariant that makes it sound. Keep a count per module in CI.
- After each change run `carrot fmt`, `carrot check`, `carrot lint` and `carrot test`.

### 1.3 When Carrot fails you

This covers compiler crashes, wrong code, missing features, misleading errors and unacceptable performance.
**Do not stop, and do not fix Carrot as part of engine work.**

1. Reduce it to the smallest program that shows the problem.
2. Search existing issues. Check `carrot explain <CODE>` and the specs to rule out intended behavior.
3. Open an issue in `RicardoMilos7/carrot` with: reproduction, expected and actual result, version, platform,
   what engine work it blocks, and a suggested direction.
4. Annotate it in `docs/blocked.md` and at the affected code (`// BLOCKED(carrot#N): ...`). Label the engine
   issue `blocked` and link the Carrot issue.
5. Commit and push unfinished work to its branch, then continue with another unblocked task.
6. At the start of every session and after each finished task, check the blocking issues. When a fix is
   **merged**, update the pinned Carrot version, confirm the reproduction passes, remove the annotation and
   resume the work.
7. If nothing unblocked is left, report that to the owner and stop.

Soundness bugs are labelled urgent and reported to the owner right away.

Keep `docs/friction-log.md`: every workaround, forced clone, unexpected `unsafe` and confusing diagnostic.

### 1.4 Working method

- The engine lives in **its own repository, `sprout`**, as a Carrot workspace. It is not an official Carrot
  package and nothing of it goes into `packages/` in the Carrot repository. Depend on it through normal
  dependencies in `carrot.toml`. Only general-purpose fixes and features belong in Carrot.
- Work one milestone at a time. A milestone closes only when its gate passes. If it is blocked, leave it open
  and take unblocked work, from a later milestone if necessary.
- **Commit small and often**, after every coherent step, and **push after each commit** so no progress is lost.
  Use a branch per issue or milestone; mark unfinished commits `WIP`. Merge into `main` only when checks pass.
  Never force-push or rewrite pushed history. Never commit secrets or large generated files.
- Keep `docs/progress.md` current (done, in progress, blocked, next), so a new session can resume from it.
- Never weaken, skip or delete a test or a performance budget to pass a gate. Report the failure instead.
- At the end of each milestone, write what works, what does not, the measurements and the open issues.
- Do not copy code or assets from Bevy, Godot, Unity or other projects. Use their ideas. Track asset licenses.

## 2. Layout

```
sprout/
  packages: core, math, jobs, ecs, reflect, assets, scene,
          render, render2d, render3d, physics (Jolt binding),
          animation, audio, input, ui, net, script_abi, app, remote
  editor/
  cli/
  games/        sample games, used as acceptance tests
  benches/
  docs/
```

Dependencies point one way: `core` depends on nothing, the runtime never
depends on the editor, and a shipped game contains no editor code.

## 3. Core and ECS

- Generational entity handles. Stale handles are detected, never dereferenced.
- Archetype storage for components, with optional sparse-set storage for frequently added or removed ones.
- Systems are plain functions. Their parameters declare what they read and write:
  queries, resources, events, commands.
- A scheduler that builds a dependency graph from those declarations and runs non-conflicting systems in parallel.
- Change detection, events, observers, deferred commands, parent/child relationships, system ordering sets.
- Plugins, app states, and separate fixed and variable timesteps.
- A work-stealing job system. No per-frame thread creation.
- Frame arenas. The steady-state game loop performs no heap allocations.
- Reflection and derives for components, shared by the inspector, serialization and hot reload.

Use Carrot's compile-time reflection and derives. If they cannot express an ergonomic query API, that is a finding:
write the API you wanted in an issue before settling for a worse one.

## 4. Rendering

**Shared:** render graph, GPU resource pools, material system, WGSL shaders with hot reload, multiple cameras,
render targets, debug drawing, GPU and CPU timing.

**2D:** batched sprites, atlases, tilemaps, text, 2D lights and shadows, particles, pixel-perfect mode.

**3D, stage A:** glTF meshes and materials, PBR, directional/point/spot lights, cascaded shadows, HDR, tone
mapping, frustum culling, instancing, skybox, transparency.

**3D, stage B:** clustered forward lighting, environment lighting, SSAO, bloom, anti-aliasing, GPU-driven
culling, level of detail, skeletal animation on the GPU.

Global illumination, virtualized geometry, texture streaming and volumetrics are required features with their
own milestones. Write a design note for each before implementing it.

### 4.1 Cameras and lighting

- Camera rigs: follow, orbit, first and third person, 2D with deadzones, rails, shake, collision avoidance,
  blending between cameras. Lens controls, exposure, depth of field, motion blur.
- Physically based light units, area lights, emissive materials, light and reflection probes, volumetric fog,
  time of day and sky, baked lightmaps, lighting presets with live preview.

**Optimized lighting:** clustered forward+ with GPU light culling; thousands of lights within a budget; a shadow
atlas with cached static shadows, per-light resolution and update rates; contact shadows; importance-based limits.
Measure GPU time and memory per lighting pass, and provide a cheaper path for mobile and web.

### 4.2 Ray tracing

- Ray traced shadows, reflections, ambient occlusion and global illumination, with temporal and spatial
  denoising. A reference path tracer in the editor for comparing results.
- The `gpu` package does not expose a ray tracing API today. Open an issue, then add ray queries and
  acceleration structures where `wgpu-native` and the hardware support them. Check what it really supports first.
- Always keep a raster fallback. A compute shader BVH tracer may serve hardware without ray tracing support.
  No game may require ray tracing unless its author chooses that.

### 4.3 Upscaling (frame generation later)

- Motion vectors, depth and jitter from the start, since everything below needs them.
- Temporal anti-aliasing, then temporal upscaling and dynamic resolution.
- **Later, not part of 1.0:** frame generation. Do not implement it until the owner asks. Keeping motion vectors
  available is enough preparation.

### 4.4 Anti-aliasing

- MSAA, SSAA, FXAA, SMAA (including its temporal variants), TAA, temporal supersampling, specular
  anti-aliasing and alpha-to-coverage. 2D: analytic edges and MSAA without blurring pixel art.
- The default high quality mode is our own temporal supersampling: stable thin geometry, little ghosting,
  sharp in motion. Keep comparison scenes and image quality metrics against a supersampled reference.
- Proprietary vendor upscalers are outside the native dependency rule; adding one needs the owner's approval.

### 4.5 Level of detail and virtualized geometry

- Automatic mesh simplification, screen-space-error selection, smooth transitions, impostors, hierarchical LOD
  for the open world, and LOD for animation, physics, AI and audio.
- Virtualized geometry: meshlet hierarchy, GPU culling and selection, crack-free transitions, on-demand
  streaming of clusters, and a raster fallback for weaker hardware, web and mobile.

### 4.6 Global illumination

Dynamic diffuse and specular indirect light that reacts to moving lights and objects, with scalable tiers:
baked, probe based, screen space and ray traced. Every tier has a measured cost and a fallback.

### 4.7 GPU particles and effects graph

Node graph for smoke, fire, explosions and destruction debris. GPU simulation with collision, forces, ribbons,
meshes, lighting, sorting and volumetric smoke. Per-effect budgets and a CPU fallback where needed.

## 5. Physics, audio, input

- **Physics:** Jolt for 3D, and for 2D by restricting bodies to a plane through its allowed degrees of freedom.
  Expose rigid bodies, joints, triggers, ray and shape casts, character controllers, continuous collision,
  sleeping, vehicles, ragdolls, soft bodies and debug drawing. Run Jolt's jobs on the engine job system.
  Cross the language boundary in batches, and keep determinism enabled where networking and replay need it.
  Jolt's threads must not call unsynchronized Carrot code: queue contact events.
- **Physics spike (M0):** falling boxes on Linux, macOS and Windows from Carrot, then check Android, iOS and web.
  Carrot's browser target cannot link native C libraries today, so file that as a blocker for web physics.
- **Audio:** the `audio` package. Mixer buses, spatial sound, streaming, effects. No allocation or locking on the
  audio thread.
- **Input:** keyboard, mouse, gamepad, touch, rebindable actions.
- **Game UI:** anchors and containers, text, focus and gamepad navigation, localization.
- **Navigation:** navmesh generation, pathfinding, steering.

### 5.1 Characters

Facial animation and capture import, lip sync from audio, strand or card hair, cloth, skin with subsurface
scattering, eyes. Each has LOD levels and a fixed budget.

### 5.2 World simulation

Water with buoyancy, vegetation with wind and interaction, weather and seasons, destructible objects with
fracturing and debris limits.

### 5.3 Adaptive audio

Interactive music driven by game state, occlusion and obstruction, reverb zones, mixing priorities, streaming,
and voice-over management with subtitles and per-language banks.

### 5.4 AI

Perception (sight, hearing, memory), planning (behavior trees, utility, goal planning), crowds with local
avoidance, squad coordination. Time-sliced within a budget, with visual debugging.

### 5.5 Vehicles and ragdolls

Wheeled vehicles with suspension, tires and drivetrain; boats and aircraft as extensions. Ragdolls with joint
limits, blending with animation and getting up.

## 6. Assets

- Stable IDs that survive renames and moves, stored in sidecar metadata files.
- Import pipeline from source files to optimized runtime formats, cached by content hash.
- Background loading with handles; dependencies tracked; reference-counted unloading.
- Hot reload of textures, models, shaders, audio and scenes.
- Text scene and prefab formats that diff and merge well in git, versioned with migrations.
- Packed archives for shipping.
- Importers treat files as untrusted: bounded sizes, no crashes on malformed input. Fuzz each one.

### 6.1 World streaming

Partition the world into cells with automatic loading and unloading around the player, predictive prefetch,
large-world coordinates, streaming of navigation, physics, AI and audio, and low-detail proxies for distance.
Plan for this from M1: entity IDs and references must survive unloading.

### 6.2 Asset streaming and memory budgets

Per-platform budgets for textures, meshes, animation, audio and scripts, enforced with priorities and eviction.
Under pressure, lower quality; never block a frame or crash. The editor shows usage against each budget.

### 6.3 Distributed builds and caching

Content-addressed local and shared caches for imports, shaders and builds; remote workers for cooking.
Outputs are reproducible. Workers are authenticated, cache entries are verified, and the build works without them.

## 7. Scripting in Carrot with hot reload

- Game code is a Carrot package built as a shared library (`[lib] kind = "shared"`) and loaded with `std.dylib`.
- The host and the module talk only through a small, versioned C ABI (`c fn`, `: C` structs, handles).
  Do not pass `List`, `String`, closures or views across it, and do not assume shared statics or allocator.
- A safe Carrot wrapper (`script_abi`) hides the ABI, so game authors write ordinary components and systems with
  no `unsafe`.
- Reload sequence: build; stop at a frame boundary; serialize module-owned state; join module jobs; drop its
  callbacks; unload; load the new file under a new name; migrate state by field name; resume.
- A failed build or an ABI mismatch keeps the old module running and shows the diagnostic in the editor.
- Released games link game code statically.

**First spike:** prove that 1,000 reload cycles neither crash nor grow memory, on Linux, macOS and Windows.
Do this before designing anything on top.

## 8. Editor

Built with `radish`, with the engine's renderer drawing the viewports. 2D and 3D are both first class.

### 8.1 Shared

**Panels:** scene tree, inspector (generated from reflection), viewports, asset browser, console with clickable
diagnostics, profiler, system schedule view, project settings. Dockable, with saved layouts.

**Editing:** multi-select, multi-object editing, search, copy and paste, unlimited undo/redo through commands,
prefabs with nesting and overrides.

**Authoring tools:** material editor, visual shader graph and particle editor, each with live preview.

**Workflow:** play, pause and frame-step; editing while playing without losing the edit scene; autosave and crash
recovery; command palette; editor plugins; one-click export.

**Never blocking:** importing, building and saving run off the UI thread, with progress and cancel.
Lists and trees are virtualized. The editor redraws only when something changed.

### 8.2 3D editor

- Fly, orbit, pan and focus cameras; orthographic views; split viewports.
- Translate, rotate and scale gizmos; local and world space; pivots; grid, angle, vertex and surface snapping.
- Accurate picking and box selection, selection outlines, hidden and locked objects.
- Blockout tools for simple level geometry, terrain sculpting and painting, scatter and foliage placement.
- Material, lighting and environment editing with live preview; debug views for colliders, normals,
  overdraw, shadow cascades and navmesh.

### 8.3 2D editor

- Pixel-accurate pan and zoom, rulers, guides, grid and pixel snapping.
- Sprite slicing, atlas preview, pivot and collision polygon editing.
- Tilemaps with layers, brushes, fill, autotiling, per-tile collision and isometric and hexagonal grids.
- Draw order and parallax layers, 2D lights and occluders, game UI layout with device size previews.

### 8.4 Process model

The game runs in a separate process from the editor, so a crashing script cannot lose unsaved work.
The reload host is that game process.

**Second spike:** show a continuously rendering GPU viewport inside a Radish window at full frame rate, without
reading pixels back to the CPU. If Radish cannot, open an issue and add the feature.

## 9. Animation

- Timeline and curve editor for any reflected property, with events that call game code.
- 2D: frame animation from sprite sheets, cutout rigs, bones, mesh deformation.
- 3D: skeletal and morph target animation, GPU skinning, glTF import, retargeting.
- Blending, masks, layers, additive animation, root motion.
- Visual state machine and blend tree editors with live debugging.
- Inverse kinematics and tweening.
- Extend the `gltf` package as needed; it currently covers static scenes only.

## 10. Networking

- Server-authoritative client/server, plus listen server. A headless dedicated server build.
- Reliable and unreliable channels, connection handling, authentication hooks, encryption.
- Entity replication with interest management and delta compression.
- Client prediction, server reconciliation, interpolation, lag compensation.
- RPCs declared in game code, checked at compile time.
- UDP on native targets. Browsers cannot open raw UDP sockets, so the web needs WebSocket or WebTransport.
- A network simulator for latency, loss and reordering, used in tests; bandwidth and replication profiler.
- Every packet is untrusted input: bounded, validated and fuzzed.

## 11. Platforms

| Target | Editor | Games |
| --- | --- | --- |
| Linux, macOS, Windows | yes | yes |
| Web (`wasm32-browser`) | no | yes |
| Android, iOS | no | yes |

- Add targets in this order: Linux, Windows, macOS, web, Android, iOS. CI builds all supported ones.
- Web and mobile support in Carrot is newer than desktop. **Third spike, in M0:** draw a triangle with `gpu` on
  web, Android and iOS, with input and sound. File issues for whatever is missing.
- The browser target does not have native threads or dynamic libraries, so the job system needs a
  single-threaded mode and game code links statically.
- Hot reload of code is required on desktop only. Web and mobile rebuild and relaunch; assets may reload remotely.
- Touch input, screen safe areas, suspend/resume, lost GPU surfaces, per-platform texture formats and size limits.
- `sprout export <target>` produces a runnable package. Signing keys are supplied by the owner and never committed.

## 12. Agent operation

**Requirement:** an agent can do everything a person can do in the editor, without a mouse or a screen.

- One command layer. The editor UI, the CLI and the remote API all call the same commands, so no feature can be
  GUI only. This is also what undo/redo records.
- `sprout` CLI: create, build, run, test, import, export and query, with `--json` output and meaningful exit codes.
- A local JSON-RPC server, also exposed as an MCP server, to inspect and edit scenes, entities, components and
  assets, control play mode, send input, step frames, read logs and profiler data, and take screenshots.
- A self-describing schema of every command and component type, generated from reflection.
- Headless mode with offscreen rendering; fixed timestep, seeded randomness, input recording and replay.
- Structured errors with a code, location and suggested fix.
- Text project files with stable ordering, so changes are readable in a diff.
- Ship a `skills/sprout/SKILL.md` that teaches an agent to use the engine, with examples checked in CI.
- Security: the server is off by default, listens on localhost only, requires a token, and is never part of a
  shipped game. Commands cannot write outside the project.

**Test of this requirement:** a fresh agent, given only the skill, builds a small 2D and 3D level, plays both,
finds a planted bug from logs and screenshots, fixes it and exports the game.

## 13. Creator tools

### 13.1 Version control in the editor

Git status, history, commit, branch and conflict resolution. Visual diff and three-way merge for scenes,
prefabs and materials. Large file support and asset locking. Never discard uncommitted work without confirmation.

### 13.2 Cutscene sequencer

One timeline for cameras, camera cuts, animation, audio, subtitles, effects and game events, with scrubbing,
nesting, skipping and video export.

### 13.3 Procedural generation

Node graphs for terrain, scattering, dungeons, roads and buildings. Seeded and reproducible, previewed live,
partly regenerable without losing hand edits, and usable at runtime.

### 13.4 Level and animation authoring

- Tiles: rule and terrain autotiling, animated tiles, tile stamps, random variation, import from image sheets.
- 3D modular kits with socket snapping, splines for roads, rivers and fences, mesh painting.
- Animation: onion skinning, pose library, automatic keying, curve smoothing, motion matching, procedural
  foot placement, live retargeting preview.
- Gameplay blocks: behavior trees, abilities, inventory, dialogue, save games.

### 13.5 Live debugging

Attach to a running game on desktop, web or a phone. Inspect and edit entities, pause, step, watch values,
break on component changes, rewind recent frames, capture a GPU frame and replay recorded input.
Debug connections are authenticated and absent from release builds.

### 13.6 Accessibility

For games: subtitles and captions, colorblind modes, text scaling, remappable and hold/toggle controls, reduced
motion and flashing, screen reader support for game UI. For the editor: full keyboard use, UI scaling, high
contrast, screen reader support.

### 13.7 Templates and samples

Templates for platformer, top-down, first person, third person, 2D puzzle and multiplayer. Each sample is small,
documented, built in CI and usable as a tutorial. Use only original or suitably licensed assets.

### 13.8 Crash reporting and telemetry

- Crash reports with symbolized stack traces, engine version and recent log, stored locally first.
- Telemetry is **opt in** and off by default. Nothing is sent before consent. No personal data, file paths or
  project content. Users can see what would be sent and withdraw consent at any time.
- The game developer chooses the server; document the format. No hidden engine telemetry.

### 13.9 Automated playtesting

Bots that play builds by script, exploration or recorded input, using the remote API. Catch crashes, stuck
states, memory growth and frame spikes; save a replay for each failure. Run nightly.

### 13.10 Localization pipeline

Text, voice and fonts: stable keys, translator export and import, plurals, right-to-left and CJK text, font
fallback, per-language voice banks, missing-string and overflow checks. Use the `i18n` package.

### 13.11 Patching and downloadable content

Versioned, signed, chunked packages with delta updates, resume and rollback. Downloadable content adds assets
and data; verify signatures before loading, and treat unsigned content as untrusted.

## 14. Performance budgets

These are targets. Record the reference machine in `docs/reference-hardware.md` before measuring. Use release
builds and report the median and 99th percentile.

| Measure | Target |
| --- | --- |
| Editor input to screen, 10,000-entity scene | under 16 ms at p99 |
| Editor cold start, small project | under 2 s |
| Editor idle CPU | under 1% |
| Script edit to running code, small game module | under 1 s goal, 3 s limit |
| Shader or texture reload | under 500 ms |
| ECS: move 100,000 entities | under 2 ms per frame |
| 2D: 100,000 sprites | 60 FPS |
| 3D: 10,000 instanced meshes with shadows | 60 FPS |
| Physics: 5,000 active 2D bodies, 1,000 3D | 60 FPS |
| 3D: 1,000 dynamic lights, 8 casting shadows | 60 FPS |
| Heap allocations per steady-state frame | 0 |

CI fails on a regression of more than 10% against the stored baseline, measured on the same machine.
If a budget cannot be met, profile it and decide whether the cause is the engine, a library or the compiler.
Compiler causes follow section 1.3.

### 14.1 Performance principles

The goal is to be the fastest engine in its class. Claim it only with measurements.

- **No stutters:** no garbage collector pauses to hide behind, no blocking I/O or shader compilation during
  play (precompile pipelines), no allocations in the steady-state loop, bounded streaming work per frame.
- **Low memory:** compact data layouts, pooled and aliased GPU resources, compressed textures, meshes and
  animation, per-system memory reporting. Set a baseline budget for an empty 2D and 3D game and keep it.
- **Speed:** data-oriented design, parallel by default, SIMD in measured hot paths, GPU-driven rendering.
- **Frame pacing:** track p50, p99, p99.9, worst frame and missed frames, not only average FPS.
- **Scalability:** quality presets per platform, tested on low-end hardware.
- **Comparison:** build the same scenes in Godot and Bevy on the same machine with comparable settings, record
  versions, and publish where Sprout wins and where it loses.

## 15. Milestones

| # | Deliverable | Gate |
| --- | --- | --- |
| M0 | Repository, issues, CI, the four spikes, a build-time measurement | Spikes pass or have issues with a plan |
| M1 | Math, jobs, ECS, reflection, command layer and CLI | ECS budget met; scheduler stress test clean under sanitizers |
| M2 | Window, input, 2D renderer, assets | Sprite budget met; a playable Pong |
| M3 | 2D physics, audio, game UI | A small platformer, written only against public APIs |
| M4 | Scripting and hot reload | Edit the platformer while it runs; state survives |
| M5 | Editor v1, 2D tools, remote API | Build a level in the editor, and again through the API only |
| M6 | 3D stage A, 3D physics, 3D editor tools | A third-person 3D demo |
| M7 | Animation, navigation, advanced editor tools | The demo gains animated enemies that pathfind |
| M8 | 3D stage B and optimization | All budgets met |
| M9 | Networking | A two-player demo that stays playable at 150 ms latency and 5% loss |
| M10 | Web and mobile export | The demo games run in a browser, on Android and on iOS |

Creator tools from section 13 land with the milestone they support, plus three later ones:

| # | Deliverable | Gate |
| --- | --- | --- |
| M11 | Version control, sequencer, procedural graphs, live debugging | A sample with a cutscene and a generated level |
| M12 | Accessibility, templates, crash reporting, telemetry | Every template builds; nothing is sent without consent |
| M13 | Ray tracing, temporal upscaling | Raster fallback works; quality and latency are measured |

| M14 | World and asset streaming, memory budgets, LOD | Cross a large world within budgets and without hitches |
| M15 | Virtualized geometry, global illumination, all anti-aliasing modes | Quality and cost measured against references |
| M16 | GPU effects, characters, world simulation, adaptive audio | A rich showcase scene within frame and memory budgets |
| M17 | Advanced AI, vehicles, ragdolls | A level with squads, a crowd and drivable vehicles |
| M18 | Distributed builds, automated playtesting | Cached rebuild is measurably faster; bots run nightly |
| M19 | Localization, patching, downloadable content | Ship a delta patch and a content pack in a second language |

M14 comes before content-heavy work even though its number is higher than M11 to M13: run it after M8.

## 16. Quality

- Unit tests per package, plus headless tests for the runtime and editor commands.
- Golden-image tests for rendering, with tolerances.
- Property tests for the ECS against a simple reference model.
- `carrot fuzz` on every parser and importer.
- Debug and release on Linux, macOS and Windows, with sanitizers where Carrot supports them.
- A nightly soak test: thousands of spawns, loads and reloads with flat memory.

## 17. Definition of done for 1.0

A person who has never seen the engine can install it, follow the tutorial, make a small 2D and a small 3D game
in the editor, change scripts while playing, and export builds for desktop, web and mobile. The agent test in section 12 passes. All budgets pass,
and every known limitation is written down.
