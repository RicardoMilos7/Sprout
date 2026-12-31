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
latency. With the new Carrot pin, the real release Wasm and Chromium156.0.8078.159
passed the initial Market runtime rehearsal using a separately projected small
startup packet. The full actual CLI archive and larger multipart qualification
are the hosted/local acceptance gate above; do not close #193 until those
receipts and the remaining native-world browser gaps are resolved.
