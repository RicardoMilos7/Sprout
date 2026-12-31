# Open-issue integration status — 2026-12-31

This is a working branch, not a release or a claim that every open issue is closed. Earlier receipts used Carrot `21d84931de7f` / LLVM 23.1.9. New migration work uses the exact compiler pin below; earlier results are not silently attributed to the new revision. Native here means Linux x64 unless otherwise stated. GPU figures from the local Vulkan software implementation are not physical reference-PC results. Wasm executing under Node is not a real browser. Hosted, physical-device, accessibility, and upstream-blocked evidence remain distinct. See individual package docs and [progress](progress.md) for reproduction commands and full measurements.

| Issue | Status | Evidence / remaining work |
|---|---|---|
| [#200 Small gaps of `sprout_game`: requirements through `Exclusive`, and time that particles ignore](https://github.com/RicardoMilos7/Sprout/issues/200) | Implemented, native tested | Required components through Exclusive; particle speed 0/1/2 and camera while paused. |
| [#199 Try the engine on other computers, graphics cards and by ear](https://github.com/RicardoMilos7/Sprout/issues/199) | Physical gate | Device checklist only; real GPUs, audio, two-person/controller, clean PCs required. |
| [#198 Large resources cost nothing in frames that do not change them](https://github.com/RicardoMilos7/Sprout/issues/198) | Implemented, local benchmark and focused tests added | Unused ResMut 0 comparisons; 10×10k tracked rows 5.647ms→6.821µs (local Linux x86-64, compiler 21d84931de7f). World shows sampled frame count/time; new World-panel UI, report round-trip and changed() semantics tests passed on the exact pin (`packages/game` 4/4, `packages/editor_play` 1/1, `editor/desktop` World caption 1/1). Remaining gate: reference-PC measurement (recipe in packages/game/README.md); no reference-PC number claimed. |
| [#197 Open a large table and change a day of its rows within one frame](https://github.com/RicardoMilos7/Sprout/issues/197) | Stage gate passed; mounted budget partial | 10k/12 columns progressive 512 rows; latest Stage first 2.82ms, 19 further worst 6.83ms, 400 distinct edits worst 2.04ms. Mounted software 38.83ms first and sorted median 10.72ms. Row-local memo revisions and nonmemoized moving geometry wrapper passed 11 native Driver tests (scroll, reorder, accessibility and focus); final performance not established, no reference-PC claim. |
| [#196 Draw an element of a screen in game code, and show made textures in it](https://github.com/RicardoMilos7/Sprout/issues/196) | Implemented, exact-pin Player and Game tests pass | Made texture generations, typed drawing events, real 2D and 3D camera captures, stable untouched textures; mounted tests for a made texture updating `Ui.picture`, pointer press mapping to `ScreenPoint`, assistive activation center and Canvas name, plus plain-data picture/drawing/camera wire and Stage event decoding pass in the exact-pin Player suite (172 passed, 4 ignored), `packages/game` new screen/plain-data test 1/1 and `packages/screens` 33/33. No physical assistive-technology trial was performed. |
| [#195 See a change of a script in the game within one second](https://github.com/RicardoMilos7/Sprout/issues/195) | Partial | Measured compiler/link/swap and optimized fingerprints, save codec and temporary allocation; real Realm warm reload ~6s, misses 1s. Exact pinned guest-boundary restore independently improved 15.59% in paired ABBA (168.159→141.941 ms), not end-to-end live reload. |
| [#194 Network games: join without waiting, carry more players, and play between real computers](https://github.com/RicardoMilos7/Sprout/issues/194) | Implemented, real local sockets and Wasm | Actual 200 WSS peers, 1600 echoes, thread/RSS/CPU reductions; real UDP+WSS native and compiled Wasm Node sessions; actual Chromium WebTransport + native UDP pairing passed later; physical separate computers and 200 H3 peers pending. |
| [#193 Export games with scenes to the web](https://github.com/RicardoMilos7/Sprout/issues/193) | Partial / capability refusal; new web-scene payload test passes | Authored screen-scene Market sample and world-2d-v1 Garden payload/client tests now cover screens, data files, localStorage save/refusal/fresh restore and fresh CLI ZIP manifest/startup/multipart checks; `cli` focused tests 2/2 and Node/Chromium verifiers updated. Native Jolt Hop/Room exports remain explicitly refused without a freestanding Wasm physics bridge, and full fresh CLI ZIP browser execution plus named browser/physics gates remain pending. |
| [#192 Export for another system, and leave out files that are not used](https://github.com/RicardoMilos7/Sprout/issues/192) | Partial, cross-target packaging and tests pass; real other-OS run pending | Opt-in unused media pruning/keep list/sidecars, named-scene media validation, target-aware scene/player packaging, ELF/PE/Mach-O image validation and clear unsupported/missing-target-provider refusals; `packages/export` 20/20, CLI focused tests 2/2 and script tests 6/6 pass. Real Windows/macOS/ARM64 execution and older-desktop scene runtime with target sysroot/providers remain external gates. |
| [#191 Add plugins from git in Studio, and clean up after a removed one](https://github.com/RicardoMilos7/Sprout/issues/191) | Implemented, exact-pin GUI/backend/lint pass | Pinned Git install/update reviews, compatibility and known catalog, removal preview/undo; local tagged Git fixture verified. Project-wide saved scene/prefab removal preview and exact undo implemented. The real Radish Driver test for the World-panel Git form, catalog, missing-tag diagnostic, pinned install, no-change/update review and apply, incompatible tag refusal, removal preview and project undo passes on the exact pin (`editor/desktop`); strict Studio lint passes with no warnings and `packages/script_host` passes 67/67. A live public HTTPS server install/update was not exercised; the local tagged repository uses the same Git/Carrot resolution path. |
| [#190 Paint any level file of the project in Studio](https://github.com/RicardoMilos7/Sprout/issues/190) | Implemented, exact-pin native tests pass | Named level operations, tabs, per-file undo and save gate, headless paths, per-file level drafts, undo-to-clean/discard retirement with multi-level restart tests added. All 11 Studio tile tests and the `editor` service clean-undo test pass on the exact pin; the pinned-Radish tile canvas width regression found while running them was fixed. No long-running interactive GUI crash soak was performed. |
| [#189 Rename a data entry everywhere it is used](https://github.com/RicardoMilos7/Sprout/issues/189) | Implemented; exact-pin script-host/Studio/CLI tests pass; reference-PC budget pending | Typed data/scene/prefab/screen/widget event payload rename with preview+undo and conflict refusal; file rename from Studio and CLI with code file:line audit; 10k-row bulk pipeline 236.86→11.82ms local at an earlier pin, not reference-PC Studio latency. On the exact pin, `packages/script_host` passes 67/67 (typed screen/widget rename), the Studio Data-panel rename test passes, and the CLI rename-data focused test passes 1/1. Reference-PC under-0.3s budget remains unmeasured. |
| [#188 Edit maps, sets, enums with data and long lists in the Inspector](https://github.com/RicardoMilos7/Sprout/issues/188) | Implemented, exact-pin native tests pass | Maps, sets, enum payload per-object drafts, long lists/page, multiple object undo and shared Data controls; the in-process Stage running-game Driver test and Data-panel parity test passed on the exact pin (`editor/desktop`: 11 field/Inspector tests and the Data-panel test), and live Set optimistic ordering was fixed. |
| [#187 Dark places in 2D scenes, and lights on every kind of map](https://github.com/RicardoMilos7/Sprout/issues/187) | Implemented, exact-pin mounted/oracle tests pass; example runtime/real GPU pending | Ambient light colour/strength, diamond/hex/rect tile walls, depth/layer interleaving, software Level-pane/scene-view masks, exact `tile_depth` RGBA probes, a new mounted Studio test proving scene view and tile pane show identical day/night/lamp/wall-shadow pixels, and a new `day_night_lamp` example exist; `editor/desktop` light oracle test and `packages/level2d` 15/15 pass on the exact pin. The two examples compile but their runtime requires a native GPU provider (`wgpu-native` was unavailable on this host); physical/real-GPU display qualification remains pending. |
| [#186 Change a part of a made mesh, and let its shader cut its shadow](https://github.com/RicardoMilos7/Sprout/issues/186) | Implemented, exact-pin native tests pass; GPU benchmark/oracle runs pending | Indexed partial mesh patches (multi-corner, unreferenced, shrinking, invalid/stale), opt-in `// sprout: cutout` shadow/contact coverage and WGSL contract, and lazy R32 numeric-texture single-resident planning; `packages/player` 185 tests, `packages/render3d` focused test and `packages/game_shader` 6/6 pass on the exact pin. The ignored 200k-triangle 1% benchmark and numeric-texture GPU readback oracle need a native GPU adapter and were not executed here. |
| [#185 Compile shaders faster on Windows, and bring what hardware rays need](https://github.com/RicardoMilos7/Sprout/issues/185) | Partial / upstream | Publisher opt-in DXC manifest+hash validation and application-local discovery implemented, license review/physical clean Windows required. Carrot #2289 pipeline cache API and #2308 provider discovery/DX12 implementation missing. |
| [#184 Smooth edges of moving characters and particles](https://github.com/RicardoMilos7/Sprout/issues/184) | Partial | Prior skinned/morphed palette and exact motion, 10k instances; animated AA fixture actual software results, TAA +8.727dB but flicker worsens; reference system/particle/sprite/traced light gate remains. |
| [#183 Change the detail of huge meshes without visible steps](https://github.com/RicardoMilos7/Sprout/issues/183) | Partial | Conservative page-priority prune 1000-object local median .422→.089ms; transitions/import normal maps, real large scene reference gate pending. |
| [#182 Place light probes by hand, with fewer leaks, and let metal show its surroundings](https://github.com/RicardoMilos7/Sprout/issues/182) | Partial | Reflection panorama/analytic sky, authored room probe fields and checked bake format; 64 turns/196 probes software memory/time gains; studio bake actions, room leakage and multi-volume visibility pending. |
| [#181 Traced light for characters, cut-out leaves, made meshes and mirrors](https://github.com/RicardoMilos7/Sprout/issues/181) | Partial | Alpha cutout rays, dynamic same-size BLAS updates and skin correctness actual Vulkan CPU/GPU parity; opt-in BLAS reuse with fail-closed place publication passed twelve actual moving traces, +18,432 known GPU bytes, fenced software median 683→455µs in four paired processes (3/4 faster; default unchanged); ordinary translucent secondary reflection tested with actual Vulkan ray-query and software BVH: red/blue141.71/142.26 vs independent opaque-emission oracle142.01/142.01; dielectric refraction, dirty shadows, physical hardware incomplete. |
| [#180 Layers, masks, aiming and root motion for animated models in scenes](https://github.com/RicardoMilos7/Sprout/issues/180) | Implemented, exact-pin native tests pass; native Jolt root-motion rerun/Room demo pending | Second layer/mask, world-space two-bone aim, attached named bone, signed root delta/in-place, data-authored AnimationStates/states/transitions driving Model3D and root motion, Studio preview/fields and Room demo state wiring; `packages/animation` 42/42, `packages/game` 9 focused tests, `packages/player` 185 tests and `editor/desktop` animation preview tests pass. Room demo compiles but native link/run needs Jolt libraries not built on this host; the native Jolt CharacterController root-motion test was not rerun at this pin. |
| [#179 Play long music from the disk, and let sounds follow the speed of the game](https://github.com/RicardoMilos7/Sprout/issues/179) | Implemented, exact-pin native Release tests pass; upstream seek latency/physical audio pending | Bounded four-codec streaming (WAV/FLAC/MP3/Vorbis), hour-long fixed-memory loops, nonblocking blocked-disk producer test, allocation-free mixing, pause/restore and long save cursors, streaming pitch following game speed, and linked Player scene playback; `packages/audio` 43/43, Player 185 tests and `packages/game` audio/cursor tests pass on the exact pin. Upstream carrot#2337 compressed seek latency and physical audio-device playback remain open. |
| [#178 Read more kinds of glTF files](https://github.com/RicardoMilos7/Sprout/issues/178) | Implemented, exact-pin native tests pass; long fuzz/GPU gates pending | External glTF sidecars and traversal refusal, vertex RGBA, optional-extension notes, transform/emissive/unlit materials, Meshopt/Draco/Basis decoding guidance, SMH3/4/5 pass-through, shared live-model limits and unlit cache identity; `packages/asset_import` 37/37, Player 185 tests and new fuzz-gate script tests (9/9 script tests) pass. The hour-long coverage-guided fuzz campaign on Linux/ASan, configured-provider runs and physical GPU pixel oracles remain pending. |
| [#177 Colliders from the shape of a model, and casts with boxes and capsules](https://github.com/RicardoMilos7/Sprout/issues/177) | Implemented; exact-pin Studio/Player tests pass, native Jolt rerun pending | Native Jolt rotated box/capsule, convex/static imported mesh, moving imported hull and 3D tile prism/hole have tests recorded earlier; Studio now draws moving model hull outlines and reports bounded collider diagnostics in the Inspector; room-demo floor Model collider is exercised by its `play_physics` walk. New hull UI/diagnostic test passes on the exact pin (`editor/desktop`) and the full Player suite (172 passed, 4 ignored) passes the new hull/stock provider tests. Native `packages/game_physics` tests were not rerun at the exact pin because the Jolt libraries are not built on this host. |
| [#176 Try game screens by hand: controller, touchscreen, screen readers, macOS and Linux](https://github.com/RicardoMilos7/Sprout/issues/176) | Physical gate | Manual device/accessibility checklist updated; no physical screen reader/controller/touch evidence. |
| [#175 Menus inside menus, and choices in menus](https://github.com/RicardoMilos7/Sprout/issues/175) | Implemented, exact-pin native tests pass | Nested lazy submenu stays in picture, diagonal pointer does not dismiss, Left/Right/Escape and controller D-pad/East move one level with focus restored, choice in menu keeps both menus open; submenu bounds, accessibility Menu/open-expanded state and choice-expanded tests pass in the exact-pin full Player suite (172 passed, 4 ignored). No physical controller or screen-reader trial was performed. |
| [#174 Shortcuts with Ctrl, Shift and Alt](https://github.com/RicardoMilos7/Sprout/issues/174) | Implemented, exact-pin native tests pass | Chord/matching (Ctrl, Shift, Alt, Cmd), rebind with Tab/Enter/Escape/Cancel, text/clipboard safety and platform formatting; fixed Studio Input panel to ignore usual shared controls such as left/move_x and pad_a/jump like runtime; Alt/Cmd chord and real Keys-window capture tests pass in the exact-pin Player suite, `packages/input` passes 21/21 and both Studio Input-panel tests pass in `editor/desktop`. No physical keyboard/controller trial was performed. |
| [#173 Open menus and tooltips on a touchscreen](https://github.com/RicardoMilos7/Sprout/issues/173) | Implemented, exact-pin native gesture tests pass; real touchscreen trial pending | Long press on button/row/world/tooltip-only, both menu then tooltip reachable, tap/drag/scroll suppression, touch window title move and 14px edge resize pass in the exact-pin Player suite. One real touchscreen trial remains required by the issue. |
| [#172 Drag things and move windows without a pointer](https://github.com/RicardoMilos7/Sprout/issues/172) | Implemented, exact-pin UI tests and playthroughs pass | Keyboard/controller row-drop, refusal shown and live-announced, focus/cancel, window move/resize/front/persistence, world selection, and no-pointer Stage playthroughs for realm-demo and atlas-demo pass on the exact pin (Player 172 passed, 4 ignored; realm-demo 2/2; atlas-demo 1/1). No physical-device session was performed. |
| [#171 macOS: Studio's debugger check never stops in a game's own code](https://github.com/RicardoMilos7/Sprout/issues/171) | Hosted gate | dSYM diagnostics and Linux DAP Locals probe; Apple Silicon native breakpoint check not yet run. |
| [#170 [Feature] Ship engine packages as .ctlib so games do not compile engine source](https://github.com/RicardoMilos7/Sprout/issues/170) | Implemented, local installed SDK test at 21d84931de7f; current 46770 pin pending | Linux 20 archives, Mover 20.102→1.600s single cold pair and damaged-archive source fallback (1.168s healthy vs 12.354s) were recorded at compiler 21d84931de7f, with byte-identical two-frame output. Python tests now cover wrong engine commit/compiler pin/target/profile/flags rejection, host-only target shipping with explicit cross-target export requests, stage notices/checksums/portable engine, and check_install archive consumption. Current-pin Linux/macOS/Windows package and cold-budget gates pending. |
| [#169 Design game screens in Studio without code](https://github.com/RicardoMilos7/Sprout/issues/169) | Partial, exact-pin mounted tests pass; shared-library refresh/demo pending | Real Studio screen workspace with palette/tree/drag/snapping/undo, typed resource/event bindings, grid columns, example data, language/size preview, reusable typed pieces with overrides/reset/update/error handling and mounted refresh tests; `packages/screens` 30/30, `editor/desktop` focused screen tests 10/10, Player live piece-edit state retention passes and Stage refresh refuses malformed markup/duplicate keys without partial publication. The gated shared-library GameRun live-refresh test/example and a combined authored menu/settings/sortable-table demo were not executed here. |
| [#166 Lockstep networking: send inputs instead of the world](https://github.com/RicardoMilos7/Sprout/issues/166) | Implemented, real native two-process test | WAN-conditioned encrypted UDP, exact state/replay and reconnect at tick12, second SPS2 restore; no separate physical network claim. |
| [#165 Large saves in the background](https://github.com/RicardoMilos7/Sprout/issues/165) | Implemented, exact-pin native tests pass; reference-PC timing pending | SPS2/LZ4 compressed campaigns, game-set slot limits, background writer, bounded catalog, readable/legacy load and atomic no-clobber publication; `packages/save_io` 12/12 on the exact pin covers compression/refusal, opt-out field rejection, refusal preserving old bytes, metadata, 300k save/load and browser-readable receipts. Local Linux Release 300k save submission was 868.8 us; the reference-PC under-16 ms gate and standalone 300k example receipt remain pending. |
| [#164 Translate games made with `sprout_game`](https://github.com/RicardoMilos7/Sprout/issues/164) | Implemented, exact-pin native tests pass; reference-PC timing pending | Native text keys/typed args, live language switch, number/date/money formatting, catalog authoring/audit, declared language font validation and required-font export bundling; `packages/l10n` 15/15, `packages/export` 20/20, Player 185 tests pass, and the mounted Studio side-by-side translation/save/Screens-preview test passes on the exact pin. The 50,000-key under-500 ms reference-PC gate is not measured here. |
| [#163 Load extra content from players: mod folders](https://github.com/RicardoMilos7/Sprout/issues/163) | Implemented, exact-pin native tests pass | Bounded local/ZIP data-only mods, dependency conflicts and save identity; `packages/mods` passes 10/10 with all six content kinds, name/version/dependencies, missing/mismatched/cyclic/malformed roots, ZIP traversal/truncation/oversize refusal; `packages/save_io` 12/12 preserves exact mod receipts through real Stage save/load, and Player tests cover mod listing/conflict/error reporting and switching back without changing the project. |
| [#158 The same game on every computer: fixed-point numbers, random streams and state checks](https://github.com/RicardoMilos7/Sprout/issues/158) | Native Linux oracle passed | 100k exact ticks digest, fixed-point/named RNG, diff; same-current-pin hosted Windows/Linux ARM/Apple proof pending. |
| [#157 Run whole game systems in parallel and off the drawing thread](https://github.com/RicardoMilos7/Sprout/issues/157) | Partial | Owned Stage off drawing, ordered parallel query/commands, deterministic deferred tick work, profiler; opt-in ordinary owned resource projections run on real workers, native 3/3 including exact serial/parallel Stage saves; reference/TSan whole-engine gate pending. |
| [#156 Simulate a whole world of entities within the frame budget](https://github.com/RicardoMilos7/Sprout/issues/156) | Implemented, local budget | 300k real authored/Stage rows, fixed tick p50 1.499ms, paged index and relation reverse lookup; CI now summarizes and fails reproducible >10% slowdowns (main exit/report boundary unit-tested); reference hardware and hosted gate receipt pending. |
| [#154 Let games and plugins add their own tools to Studio](https://github.com/RicardoMilos7/Sprout/issues/154) | Partial | Trusted child editor tool planning, approval/undo, bounded/stale/crash tests; custom Radish panels/viewport/persistent reload and authored sample incomplete. |
| [#151 Draw tens of thousands of models from game code](https://github.com/RicardoMilos7/Sprout/issues/151) | Partial | Static 60k and shared 10k animated instance actual software GPU; static and animation LOD and real 60FPS hardware gate pending. |
| [#150 Draw thousands of sharp texts and icons in the world](https://github.com/RicardoMilos7/Sprout/issues/150) | Partial | Stable screen-size marker/priority overlap, Signed circular arc, shaped-cluster tracking, outline/shadow native raster 4/4; actual Stage 2D/3D curve edits 860/233 pixels and style edits 2091/574 changed pixels, idle captures retained. Arbitrary curves, multilingual provider and hardware workload pending. |
| [#149 Ask what is under the pointer or inside a box on the screen](https://github.com/RicardoMilos7/Sprout/issues/149) | Implemented, exact-pin focused tests pass; reference-PC timing pending | Screen BVH and real skinned mesh parity, GUI occlusion and layer/options; layer masks, nearest/all ordering, 2D box picks, real sprite alpha and animated sheet frame picks, named 2D camera `ToScreen`/`ToWorld`, and a mounted interface control covering a world object pass in the exact-pin Player suite. The 10,000-object host benchmark exists; reference-PC point/box timings remain pending. |
| [#146 Charts and node diagrams for game screens](https://github.com/RicardoMilos7/Sprout/issues/146) | Implemented, exact-pin portable/mounted tests pass; reference 60fps/hardware pending | Line/area/grouped/stacked/pie plus typed hover and 500-node ordinary child diagram; mounted chart tests for slider name/description/range/exact unthinned readout, live-region announcements from keyboard and pointer, text legend, thinning order/extrema preservation, diagram canvas name/role/keyboard description and 500-link paint pass on the exact pin (`packages/screens` 33/33 and Player 172 passed, 4 ignored). Reference 60fps/accessibility hardware pending. |
| [#145 Themes for game interfaces: skins, fonts, icons and scale](https://github.com/RicardoMilos7/Sprout/issues/145) | Implemented, exact-pin native tests and skin example pass | Theme inheritance/atlas states/scale, missing icon warning/checker; 720p/4K 75/200% example checks accessibility roles/bounds and button/check/choice pressed-state sound cues, plus colour-blind palettes and reduced motion; approved mod atlas and parent live reload verified natively. The exact-pin full Player suite (172 passed, 4 ignored) and `screen_skin` example pass at 1280x720 and 3840x2160 at 0.75/2.0 scale. No physical display or assistive-device trial was performed. |
| [#144 Rich text with icons, links and wrapping](https://github.com/RicardoMilos7/Sprout/issues/144) | Partial / upstream | Native fallback glyph run and width/raster consistency, bold multilingual source check; native weighted multilingual oracle 1/1 across six scripts (advance/coverage); Windows provider-free font support #2283 remains pending. |
| [#139 What the engine lacks for a big grand strategy game](https://github.com/RicardoMilos7/Sprout/issues/139) | Umbrella | Grand-strategy tracker remains open; dependency gates not all met. |
| [#135 Come back to the Carrot fixes: undo each workaround when a release has it](https://github.com/RicardoMilos7/Sprout/issues/135) | Upstream tracker | Do not remove workarounds until exact pin carries fixes and real verification passes. |
| [#61 [M10] Package Android and iOS apps through the same export CLI](https://github.com/RicardoMilos7/Sprout/issues/61) | Partial / hosted device gate | Android/iOS unsigned builds and native C ABI input/recreate/relaunch; revised emulator/simulator input and physical install gates not yet rerun. |
| [#59 [M10] Gate: web and mobile export](https://github.com/RicardoMilos7/Sprout/issues/59) | Umbrella | Web and mobile gate remains open until real sample runs. |

## Migration receipts with Carrot 46770beb526b

The compiler and package migration is still in progress. Coherent changes are
pushed to this branch while their remaining hosted/native gates run.

- #178: project reading now preserves supported Meshopt, Draco and Basis
  extensions and HDR emissive strength. Native asset_import **33/33** with
  actual configured Meshopt/Draco/Basis decodes, strict lint and exact required
  material metadata, 200001 indexed triangles split into two render parts,
  and rejected lower budgets. Backward-compatible SMH3 retains
  vertex RGBA, including alpha. SMH4 retains independent per-map UV affine
  transforms/effective set, unlit and HDR emission; native asset serialization
  **4/4** across SMH2/3/4, source and strict lint checks passed. SMH5 now also preserves independent underlying UV streams on a primitive;
  see the subsequent GPU receipts. Actual Mesa
  llvmpipe/Vulkan GPU oracle: 16,384 RGBA channels exact vs independent
  baked-UV reference, 2,640 changed vs identity; unlit full-frame exact
  under bright/dark lighting. Physical GPU and long fuzz runs pending.
- #197: child-only lazy row retention and independent roving cell/Tab focus.
  Actual native Player Driver **10/10** with the corrected compiler, including
  direct focus of previously non-Tab cells and moving stripe/identity. Actual
  llvmpipe 10k×12 report-only: same 4,754,725 wire bytes, 35 mounted rows,
  1,363 retained elements vs 1,398. Fenced open median/worst 20.14/83.39ms;
  400 unsorted edits fenced 3.90/13.08ms, sorted 10.22/19.72ms. Opening
  and sorted worst miss the budget; no controlled gain or reference-PC pass.
- #144: weighted rich text now requests and measures the native face it paints.
  Source check and native multilingual oracle **1/1** pass across six scripts
  at 1.25 scale (advance parity, native regular-covered glyph coverage/shape
  and nonempty atlas). Provider-free Windows glyph coverage remains separate.
- #179: official bounded cancellable FileDecoder integration for four codecs,
  producer-owned streams and decoded-size policy. Native Release audio suite **34/34** (real WAV/FLAC/MP3/Vorbis files, rational interpolation, saved phase, producer/mixer PCM parity, no underruns, cancellation). Live listener cursor serialization is not
  implied by requested-start serialization. Actual Release 60s vs 3600s
  8kHz mono silence files, 8192 interpolated frames: peak RSS KiB WAV
  1320/1320, FLAC 1320/1320, MP3 1320/1320, Vorbis 1576/1572. Hot-path
  allocation run 1 vs 1000 mixer blocks: both 30 allocations/15240 bytes
  (setup). No physical playback or worst-case disk claim. Linked and dynamic
  Studio callback-receipt save/restore paths now source-checked, ABI 15;
  native DSO/save tests and gapless active seek remain pending.
- #165/#193: atomic no-replace and descriptor-bound bounded reads source-check
  with native save and project code; game_data 7/7 and competing native
  no-clobber 2/2. Node storage adapter roundtripped 2,097,153 UTF-8 bytes
  with quota, cancel and cross-namespace refusal. Full Stage Release Wasm
  passed actual Chromium via the production Commands.save_slot/load_slot
  path: fresh instance, readable/legacy campaign, >2 MiB UTF-8 transfer,
  partial/cancelled, quota, cross-game and checksum refusal. Actual authored
  scene Market exported via actual native CLI ZIP (4,938,430 bytes, ten entries,
  Wasm 4,798,998 bytes, startup 3,948 bytes), extracted manifest/receipt bytes
  verified; sandboxed Chromium 156 first 90.3ms/remount 29ms, 120 callbacks
  p50/p99 0.3/1.9ms, real name/caret/data/purchase/save/quota/fresh load.
  Separate 1,875,864-byte startup with unchanged extracted Wasm+hosts and
  524,288-byte ordinary file passed Chromium (first 166.3ms p50/p99 0.4/6ms).
  Updated CLI emitting the larger payload and playable browser physics scenes
  remain unverified; Hop/Room explicitly refused. Full native save_io attempt
  was host-killed; later focused native save_io **3/3** passed descriptor-bound
  replacement/oversize/link, synced predecessor/config separation, and catalog
  lifecycle. No full-suite claim.
- #194: opt-in secure WebTransport integration, separate UDP port and bounded
  actor sharing seats, exact HTTPS origin/path, ticket and framed fallback.
  Native source and Node WSS regressions pass. Actual Chromium 156 Wasm
  WebTransport + native UDP Stage joined the same authority; 49/62 frames,
  exact x=600, peers/pong/rejection and two clean leave replies. Wrong pin,
  ticket and origin refused. This is local real transport, not physical
  multi-computer or 200 H3 peer scale. Separate verified real WSS under Chromium
  with browser sandbox ON and isolated NSS CA: 46 browser / 63 native UDP
  frames, exact x=600 and authority two leave/replies, peers and refusal.
  No TLS bypass.
- #157: ordinary resource handlers can opt into bounded owned disjoint worker
  projections with deterministic publish and serial barriers. Source checks
  pass; actual native Debug **3/3** passed after ordering change-window
  receipts, including 24 exact serial/parallel Stage saves, two distinct
  workers rendezvousing, and pre-start alias rejection. TSan and throughput
  measurements pending.
- #185: optional authenticated Vulkan forward pipeline cache, bounded private
  path and config-key validation, ordinary fallback. Actual 20 fresh software
  Vulkan processes byte-identical (16,384 channels), 5/5 trusted imports and
  tampered/foreign/symlink records refused. Two timing sessions disagree;
  cache is opt-in. Native Windows DX12/Metal persistence remains unavailable.
- #195: typed one-pass compatible-value restoration and diagnostics source
  checks pass. Same-pin Linux Release Realm C-boundary baseline: 7,792,326
  byte quoted save, four checked byte-identical restores 166.6–219.3ms.
  Candidate and end-to-end native development reload remain unmeasured.
- #163: native mods **7/7**, cross-source checks Windows/x64, Apple Silicon
  and Linux ARM64. Same exact native fixture before/after bounded reads:
  requested heap bytes 2,401,726 → 44,094 (98.16% less), allocations
  681 → 693. Not wall time/RSS. Mounted campaign regression pending.
- #169: portable screen suite **25/25**, Studio visual authoring path source
  checked. Mounted native gesture regression pending.
- #192: native Linux Draco runtime stage and original LICENSE/NOTICE bytes
  verified; launcher source checks Linux/Windows/Apple Silicon. Hosted
  codec gates require actual pinned native Draco rather than silently skipping.
  Publisher signatures and hardware remain unverified. Mobile sample source
  checks 8/8 (two apps × Android arm64/x64, iOS device/simulator arm64),
  no actual mobile execution on this host.
- Media provenance and notice checks pass with upstream repaired packages.
  All 62 Python tooling tests passed before subsequent source changes; latest integrated Studio packaging 38 enumerated (34 pass, 4 skipped), benchmark gate tests 18/18; the
  media inventory suite was rerun on each new fixture checkpoint. Latest
  integrated scripting suite ran 62 tests (61 passed, 1 skipped) after
  fuzz corpus provenance was recorded.

## Upstream reports

See [Blocked work](blocked.md#december-31-open-issue-integration-additional-upstream-reports) for the compiler, standard library, Radish, GPU, audio, glTF and networking follow-ups discovered with this pin.

## Upstream-first handoff

Upstream repairs are open in [Carrot PR #2335](https://github.com/RicardoMilos7/carrot/pull/2335). This development branch temporarily pins its public, exact head `46770beb526bb20bfa7976a1c317b33d1c7c1755` (0.14.0, LLVM 23.1.9); the locally built compiler reports that revision, and all 29 tracked lockfiles were refreshed offline. This is not a released or merged Carrot revision. Replace the pin with the corresponding accepted revision after upstream CI and merge, and rerun the gates. The PR contains 43 issue closure references; #2306 normally trusted public-CA browser evidence and #2331 WASI GPU capability remain open. The browser screen-scene export has actual extracted CLI ZIP evidence; a separate larger startup stress passed, but direct updated CLI large-archive and playable Jolt scene verification remain pending. Resume using an exact tested revision of the upstream fix branch; keep physical-device and hosted-CI receipts explicit.

### Subsequent implementation and verification checkpoints

- #163: native Linux exact-pin linked save_io dispatcher **11/11** passed,
  including physical mounted legacy catalog, padded malformed prefix, real
  Stage Commands save/load with exact mod identity, rejection of missing or
  changed mods without mutation, and restored value 42. A separate native
  duplicate/hybrid envelope regression passed 1/1. This is native execution,
  not just source checking; no physical power-loss durability claim.
- #169: actual mounted native Studio designer drag regression **1/1** passed
  (palette, group, snapped resize, undo, move, cancel and Interact). Portable
  screen tests 27/27 and localization 13/13 passed. Reusable typed widget
  definitions, asset/localization closure, save-selection/insert/override/reset
  and undo/redo preview now implemented; new mounted reusable-piece gate
  remains to run. Studio source and strict lint passed.
- #197: optional per-phase instrumentation reports guest diff/pack, decode,
  host apply, layout, drawing submission and GPU queue fence without changing
  strict budgets. Flat appends retain unchanged row revisions (511 of 512 in
  the focused source-checked scenario); native timing is still pending.
- #179: replacement producer prebuffers the bounded ring before transferring
  an accepted generation to the mixer and fading the old voice. Native Release
  primitive tests **8/8** passed. Full audio suite **41/41**, actual linked
  Player audio actor and active-seek tests **5/5**, Game campaign pack/COW
  **2/2** passed. Native DSO host/guest test passed: real compiled ABI15 image, real
  ScriptLibrary host, exact campaign callback receipt, corrupt load refusal
  and deliberate ABI14-only old image negotiation refusal. Upstream #2337
  still tracks compressed seek latency.
- #181: real software GL packed-depth shadows/SSAO and Vulkan forced/direct
  paths each matched 101,376 analytic pixels, 8,256 contact probes and 3,072
  preserved direct/emissive channels, including resize and cutout oracles.
  Native render3d 46 passed / 1 ignored, Windows/Apple/browser source and
  strict lint checks passed. No physical GPU timing claim.
- #193: shape-only `world-2d-v1` Canvas2D shared Stage owner, authored Seed
  Garden, camera, inputs, score and stable IDs implemented; browser/native
  source checks passed. Full extracted CLI archive and real browser gate for
  this distinct scene profile still pending, not equivalent to the previously
  verified screen-scene Market sample.

Integrated root CLI `carrot check cli --offline --locked -j1` passed with
new workspace texture lock. The full Python tooling suite passed **62/62**
with `CARROT_PACKAGES` bound to the exact development pin; media inventory
checks include the new original gardener texture.

Further source-checked authoring work adds independent theme/scale preview,
searchable typed resource bindings/event payloads, and stable keyed repeated
widget/list table generation; native mounted gates still pending. Custom
editor extensions now have a bounded typed v2 panel protocol over the existing
trusted v1 child transaction, with source-checked field/choice/action/stale
revision regressions; mounted tool panel integration is underway.

Distinct material UV verification: actual llvmpipe Vulkan **and** OpenGL
single-sample and 4x MSAA rendered one SMH5 material with five authored map
coordinate streams identically to an independently transformed two-material
reference (16,384 RGBA channels per frame, delta zero, repeat exact). Wrong
shared coordinates changed 9,993 / 9,989 channels; the ordinary 48-byte
vertex path is unchanged, and distinct meshes add 32 immutable bytes per
corner. Windows x64, Apple Silicon and browser source checks passed.

#195 paired same-compiler release ABBA ABBA: 4 processes and 16 measured
restores per variant, exact 7,792,326-byte quoted Save and 7,792,338-byte
Restore parity after every round. Median 168.159→141.941 ms (15.59% lower).
[Raw receipt](../games/realm-demo/benchmarks/reload-boundary-linux.json)
records scope and samples; the 1-second whole-dev-build target remains open.

#194 real Chromium H3 local fleet gates: 32 and 48 simultaneous authenticated
sessions, one excess legitimate seat refused, reclaimed seat admitted,
257/385 exact mixed reliable/datagram echoes, zero remaining sessions.
Observed native O0 server peak RSS 16,824/17,864 KiB and 15 threads; loopback
join p50/p99 20.9/41.1ms and 24.8/45.0ms; echo 5.0/9.1ms and 5.3/8.0ms.
Not a physical network or reference-hardware claim. The provider caps at 64
and upstream #2342 tracks the 200-seat requirement.

Follow-up distinct UV gate: actual Vulkan and GL mixed ordinary/secondary
pipeline orders, shared material across differently mapped meshes, and live
image replacement all matched the independent reference under one/four samples.
Vulkan-only indirect and normal/roughness surface paths also matched exactly;
GL deliberately does not claim unsupported indirect/surface execution.

Further integrated checkpoints:
- #154: native Linux headless tool-panel integration passed **8/8** (actual trusted
  child, five v2 and three v1 cases, including timeout/crash and stale revision).
  The mounted Studio fixture now checks each typed control's exact child request;
  actual mounted verification is queued.
- #169: transactional ABI16 saved-screen refresh and all-book preflight,
  keyed state preservation, paused zero-fixed-tick refresh, invalid mixed-edit
  rollback, and close of removed views are source-checked. A shared-library
  GameRun gate remains necessary; ABI15 audio receipts are historical.
- #178: integrated native SMH5 raw-UV row roundtrip and real five-channel
  authored GLB import passed **1/1 each**, with verdict cache disabled.
- #182: authored probe lattice guides and conservative thin-wall leak-risk
  hints pass source and strict lint checks; native pure guide test queued.
- #193: exact authored Garden startup projected into the actual compiled
  WebAssembly and original browser host passed Node and Chromium gameplay,
  including all three seeds, key release, flip and independent Canvas2D
  pixel checks. See the [Garden receipt](browser-scene-export.md)
  for scope; this initial test used a manually projected startup, not the
  full CLI-produced ZIP.

#186: full numeric R32 image updates avoid the persistent padded storage
backing until a sparse write or explicit storage binding. A 2048×2048 map
avoids 16 MiB of backing allocation; the source-checked planning regression
passed, but the actual GPU readback oracle has not yet run. The public
partial-region API gap was filed in upstream #2343.

#166: bounded authoritative turn ingress passed two native tests; Studio
GameRun integration is underway. No new physical network claim.

Latest integrated Python tooling suite passed **62/62** after typed navigation
and native exporter receipt integration.
