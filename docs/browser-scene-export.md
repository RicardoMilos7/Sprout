# Browser scene export status

[`sprout export web`](../cli/README.md#export-a-package-that-is-a-program-or-a-browser-site)
packages a browser program and its own `index.html`. An explicit `screen-scene-v1` profile supports a bounded authored screen-only scene; native physics/world-rendering projects are not automatically converted to a browser program. The [browser scene issue](https://github.com/RicardoMilos7/Sprout/issues/193)
remains open.

## Reproduce the boundary

With Carrot `21d84931de7f` / LLVM 23.1.9, from the engine root:

```sh
sprout export web --project-root games/hop-demo --output probe.zip --json
sprout export web --project-root games/room-demo --output probe.zip --json
carrot check games/hop-demo --target wasm32-browser --offline
carrot check games/room-demo --target wasm32-browser --offline
carrot check games/net-demo --target wasm32-browser --offline
```

- Both scene exports return `web_scene_runtime` before a build and leave no ZIP.
  The Carrot checks also fail correctly with `E0314`: the production 2D and 3D
  Jolt bindings request native `sprout_physics2d` and `Jolt` archives. A static
  Carrot entry point cannot make those machine-code archives usable in Wasm.
- `net-demo`'s current executable is a desktop host and peer. The Wasm source
  check reports `E0310` for native threads and `E0315` for OS services. Its
  desktop socket tests are not evidence that a browser joined its WebSocket.
  The separate [web yard](../games/net-demo/web/README.md) runs its Wasm
  client over actual trusted WSS in Node and HeadlessChrome **156.0.8078.159**.
  The current-pin Chromium run used the original `scripts/check_net_browser.py`
  with sandboxing on and a disposable NSS database: the certificate validated,
  native UDP completed 63 frames (41 waiting), browser WSS completed 46 frames
  (35 waiting), both reached x=600 with peer/pong/rejection receipts, and the
  authority independently reported two replies and clean departures. This is
  a real browser network gate, not evidence that the scene world renderer or
  native Jolt has been ported.
- The [Jolt WebAssembly spike](../spikes/physics/web/build.py) compiles and
  exercises a smaller, single-threaded bridge. It does not supply the production
  game physics archive or qualify either of the scene games above. Carrot already
  accepts compatible freestanding Wasm archives; these failures are not in
  themselves a Carrot compiler defect. A [C++ exception-runtime decision](https://github.com/RicardoMilos7/carrot/issues/2315)
  tracks the separate browser linkage limitation. [Carrot #2311](https://github.com/RicardoMilos7/carrot/issues/2311)
  tracks direct library checks accidentally including native-only test bodies.

## What remains to ship

1. Link the game's code and an actual browser scene runner into the Wasm guest.
   Start the same authored scene, run its systems and render it, without a
   native script image or any placeholder game.
2. Load screens, scene resources and project data from the package, and exercise
   save/reload in browser storage, including a refused write.
3. Use a verified production Wasm physics provider, or decline the physics export
   explicitly. Do not silently drop collisions to make the bundle start.
4. Verify the browser-target client joins and plays over WebSocket in a real
   page, and connect that transport to the exported scene runner.
5. Record extracted bundle and Wasm sizes, time to first working frame, and
   frame-time distributions in named browser versions. Native, Node-only and
   portable Pong evidence do not qualify the scene path.

## Experimental screen-only scene profile

The exporter contains an explicit `screen-scene-v1` profile, first
used by the actual [Market Stall](../games/screens-demo) authored scene. The
native exporter projects scenes, screens and bounded `data/` files through
the same SceneBook and Setup types as Studio. The browser-specific source
overlay is generated from the same app annotations; it omits native C exports,
not gameplay. A static browser package runs the original Stage and sends its
screen changes to accessible DOM controls. Native Jolt, world drawing, audio,
rich widgets and unsupported player capabilities are explicitly not part of this
profile. `studio_preview_meshes:true` is an explicit declaration that authored
primitive selection guides in this one screen-only project are not rendered in
the web release; dynamic world meshes, model assets and native nodes remain
rejected, not silently discarded. The original desktop game retains all of its
visuals and components. The startup packet transfers up to 8 MiB over Carrot's
bounded multipart adapter; per-frame text calls remain 1 MiB. The same mounted
host supplies bounded multipart slot saves, with actual browser Storage quota
and old-save preservation semantics.

Build the current CLI from the engine root, then:

```sh
sprout export web --project-root games/screens-demo --output market-web.zip --json
unzip games/screens-demo/market-web.zip -d /tmp/sprout-market-web
cp games/screens-demo/web/verify.mjs /tmp/sprout-market-web/
node /tmp/sprout-market-web/verify.mjs
python3 -m http.server --directory /tmp/sprout-market-web 8000
```

Open localhost:8000. The sample uses the same authored eight wares, welcome
screen, typed market rules and ordinary data. Buy something, save, reload, and
continue the stall; storage failures must preserve the previous checkpoint.
The Node verifier executes the real browser-target guest with an injected
Storage-shaped host; the Chromium gate opens the original `index.html` from
the exact extracted archive on an isolated local origin, exercises accessible
controls, actual `localStorage`, quota refusal and a fresh page restoring the
save. Run both with:

```sh
python3 cli/tests/check_scene_export.py /path/to/sprout --chromium /path/to/chromium
```

This also verifies every archive file's SHA-256, adds a disposable 512 KiB
ordinary binary fixture to force a startup packet larger than 1 MiB, and checks
that its exact bytes travel in the startup package. It reports archive/Wasm
sizes and first-frame and callback-time measurements, not GPU presentation
latency. Actual Linux x86-64 CLI export with Carrot `46770beb526b` (LLVM 23.1.9):

- `sprout export web --project-root games/screens-demo --output market-real.zip --json`
  emitted a **4,938,430-byte** ZIP, SHA-256
  `cc7c5a82fb99db2dc0c7ed2ae620d1b8eeaf973898e6507312b67cff97a40466`,
  10 entries, **4,798,998-byte** Wasm and 3,948-byte startup.
  Every manifest entry and ZIP receipt size/hash matched. Startup had eight
  authored entities, typed and ordinary data files, and no native root.
- The extracted original page ran in sandboxed HeadlessChrome **156.0.8078.159**
  on a fresh isolated HTTP origin: actual named input focus/caret, purchase,
  saved 1,399 bytes, rejected quota preserving the previous save, and restored
  name and coins from a fresh page. Node executed the same original module.
- A separate 1,875,864-byte startup stress fixture retained the **unchanged
  extracted Wasm and JavaScript hosts** and added exactly 524,288 bytes of
  ordinary binary data. Both actual Node and Chromium ran the same UI/save
  workflow across the new bounded multipart transport. This added payload
  was not emitted by the earlier CLI binary (whose original limit was 1 MiB);
  the hosted gate above builds the updated CLI and verifies full large-packet
  archive generation directly.

| Actual run | First working frame | Fresh-page remount | Frames measured | Callback p50 / p99 |
| --- | ---: | ---: | ---: | ---: |
| Original ZIP, Node | 51.87 ms | — | 123 | 0.0368 / 0.910 ms |
| Original ZIP, Chromium | 90.3 ms | 29 ms | 120 | 0.3 / 1.9 ms |
| Multipart stress, Node | 107.63 ms | — | 123 | 0.0793 / 1.845 ms |
| Multipart stress, Chromium | 166.3 ms | 126.9 ms | 120 | 0.4 / 6.0 ms |

These are one-run shared-cloud localhost timings of the synchronous game
callback, including screen application when changed; not navigation-to-pixel
or a dedicated physical reference-PC benchmark. The actual CLI still refused
Hop and Room with `web_scene_runtime`, explaining unavailable native Jolt and
world rendering before publishing any ZIP. **#193 remains open:** the screen
scene runtime, actual browser interaction and the separate real WSS game are
qualified, but Hop/Room playable world exports and full fresh large ZIP
qualification are not.

## Portable 2D world profile

`world-2d-v1` is an additional explicit profile, exercised by
[Seed Garden](../games/world-web-demo). The same annotated game and authored
scene drive both hosts; the browser receives bounded Stage body, camera and
sprite deltas, and sends input through the ordinary Controls wire. World IDs
remain exact decimal strings rather than lossy JavaScript numbers. The player
collects seeds by pure Carrot distance logic and the shared score screen updates.

```sh
sprout export web --project-root games/world-web-demo --output garden.zip --json
unzip games/world-web-demo/garden.zip -d /tmp/sprout-garden
python3 -m http.server --directory /tmp/sprout-garden 8000
```

The deliberately limited Canvas2D host draws planar rectangles, ellipses and
triangles, unsmoothed Camera2D and static Sprite2D with alpha, tint, signed
horizontal scale, layer and filtering. The exporter decodes only explicit
project-relative PNG/QOI references under `art/`, including references from
other authored scenes and prefabs (512×512 max image dimensions, 1 MiB aggregate
decoded RGBA, 128 texture names). A system may select another texture from the
profile’s explicit `textures` list; unselected files cannot be loaded dynamically.
All raw pixels are in the bounded startup packet, not untrusted URLs. Malformed
or missing capabilities fail instead of substituting blank meshes.

`world-2d-v1` is not production Jolt, 3D, GPU rendering, animated sprites,
tile-map rendering or audio. Do not select it for Hop or Room until those
separate providers exist. The hosted `check_scene_export.py` gate creates and
checks the real Garden archive, runs the extracted Wasm guest under Node, and
opens the archived first-party page in Chromium to verify input, score and
actual Canvas2D pixels. Source checks and host-model tests alone do not prove
that this full archive gate has passed.

The host maintains validated sparse delta overlays rather than cloning the
whole retained world when one object moves. A local Node microbenchmark
(`games/world-web-demo/web/bench-deltas.mjs`, four ABBA groups after warmup,
10,000 retained bodies, 1,000 one-body updates per sample) measured median
**1,277.78 ms → 1.287 ms** against the initial cloned-map implementation.
Both variants retained exactly 10,000 bodies and the same final x=99. This is
a validated host map-update microbenchmark, not Wasm frame latency, Canvas
drawing, or physical GPU performance.

The production Canvas2D host also passed an independent pixel oracle in
sandboxed HeadlessChrome **156.0.8078.159** on Linux x86-64: exact tint and
orientation, fully transparent and half-transparent layering, horizontal
mirror and removal. This test renders the actual host, but supplies synthetic
Stage deltas; the separate Garden Wasm/archive gate is needed for full
gameplay qualification.

### Actual portable garden runtime receipt

The integrated Garden guest built with Carrot `46770beb526b` / LLVM 23.1.9
as a 4,985,352-byte release Wasm (SHA-256
`2a1f470e265d3674ec509d7d43d2f5d9d9596efa37858984da9bb88fb91026aa`).
The first mount's full presentation snapshot and subsequent Sprite2D deltas
are both now exercised. The actual original Garden HTML and real compiled
guest passed the Node and sandboxed Chromium checks using a 2,704-byte
startup fixture projected from the authored scene and exact original sprite
pixels. This fixture was not yet emitted by the complete native export CLI.

| Actual guest run | First working frame | Frames measured | Callback p50 / p99 | Gameplay evidence |
| --- | ---: | ---: | ---: | --- |
| Node | 69.62 ms | 107 | 0.1194 / 1.522 ms | x=-3 to 1.9999976, three seeds hidden, sprite flips and movement stops |
| Chromium 156.0.8078.159 | 57.8 ms | 91 | 0.5 / 12.2 ms | original HTML keyboard event route, visible seed/gardener pixels, Seeds:3, released movement stops |

These are single shared-cloud localhost measurements of the synchronous
callback (including host updates), not traversal of a GPU renderer or physical
presentation latency. The Chromium gate also verifies the independent
actual Canvas2D tint, alpha, layer, mirror and removal pixel oracle.
The complete fresh CLI ZIP, larger startup archive, and native-physics
Hop/Room are separate acceptance boundaries.

The separate native exporter-payload gate subsequently passed on the same
integrated source: a real compiled Linux executable called the unmodified
`cli/src/project_io.ct` and `web_scene_payload` from `cli/src/web_scene.ct`
against the Garden's authored project. It produced a **2,902-byte** startup
packet, SHA-256
`90ffaad764c2052559898d2014c8dbbe921169d0b6225c781c40af008eb0ce79`.
All seven durable identities, names, world poses, scales, colors, mesh and
component values matched the independent fixture; the native root was empty.
The official native PNG decoder supplied all 256 exact RGBA bytes of the
selected 8×8 art file. The unchanged Wasm and original HTML then passed again
with **that actual exporter-generated startup packet**:

| Run with native-exported packet | First working frame | Frames measured | Callback p50 / p99 |
| --- | ---: | ---: | ---: |
| Node | 74.85 ms | 107 | 0.1618 / 1.822 ms |
| Sandboxed Chromium 156.0.8078.159 | 72.2 ms | 92 | 0.5 / 13.0 ms |

Both passed the real gameplay and sprite checks; the browser displayed
Seeds:3, the gardener moved to x=1.0497, and its position stopped after key
release. This verifies the actual native payload-builder-to-Wasm-to-browser
path for Garden, not the complete new CLI ZIP publication/manifest gate.
