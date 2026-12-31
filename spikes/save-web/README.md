# Save and continue in a browser

`App.for_game("org.example.orchard")` selects Sprout's browser adapter on
`wasm32-browser`. Game code still uses `Commands.save_slot("checkpoint")`,
`load_slot`, `save_settings` and `load_settings`; it cannot read arbitrary keys
or another game's data. The page owner must explicitly grant storage and use the
same stable namespace as the game. No module accesses ambient storage on load.

Copy `packages/game/browser/save-slots.mjs` and the official Carrot file
`packages/javascript/browser/interop.mjs` alongside the browser build (locally
named `interop.mjs` here). The generated `my-game.mjs` provides `instantiate`:

```js
import {instantiate} from './my-game.mjs';
import {gameSaveFunctions} from './save-slots.mjs';
import {textFunction} from './interop.mjs';

const functions = gameSaveFunctions('org.example.orchard', localStorage, textFunction);
const game = await instantiate(undefined, {functions});
// Mount and run the game as usual.
```

Saves and settings occupy separate keys under `sprout/slots/v1/<game>/` for
this web origin and browser profile. A write uses one `Storage.setItem`, so a
quota failure cannot partially replace the previous value. The official JS /
Wasm transport accepts at most 1 MiB of UTF-8 per message (including the
namespace header on writes); the origin's storage quota may be smaller.
Browsers may evict origin data and private sessions can discard it. This is
not a cloud backup or cross-origin synchronization. `sessionStorage` may be
used instead if data should deliberately expire with the tab.

**Real browser check** (set `CARROT_PACKAGES` to the official packages directory):

```sh
python3 spikes/save-web/check.py --chromium /path/to/chrome
```

The fixture mounts a fresh compiled Wasm instance for every command. With a
real isolated origin it saves 37 seeds and volume 11, restores both instead of
the new game's deliberately different defaults, then proves a missing save,
a denied namespace, an injected quota failure, and a damaged checksum are not
accepted. A second fixture explicitly enables campaign slots and writes a
pretty readable JSON save through the same browser capabilities, including
the game's title, publication date and chosen RGBA thumbnail. A fresh Wasm
instance restores it; quota failure preserves the previous readable value and
a stale index checksum is rejected. The verifier touches only three fixture
keys. The browser profile, page, and compiled output are temporary.

The 1 MiB host-call limit still applies. The browser adapter provides
read/write capabilities, not an atomic multi-key catalog rename: ordinary
native slot menu operations require a custom host-backed store that can
supply those semantics. Large browser campaign storage needs a bounded bulk
transfer and transactional storage design; see Carrot #2320.

**Portable runtime receipt.** Release browser Wasm at exact Carrot
`21d84931de7f` also passed the full verifier in Node with an isolated,
Storage-shaped in-memory host: fresh instances restored both the original
legacy saves and the readable campaign, its publication date, title and
RGBA preview. Missing, cross-game, quota and payload/index corruption
were rejected and all fixture keys were removed. This executes the actual
Wasm guest and host-call bridge; it does not certify real browser origin
storage. The Chromium command above remains the physical-browser gate.

To run just that portable runtime check:

```sh
mkdir -p save-web-check
carrot build spikes/save-web --locked --offline --target wasm32-browser --release -j1 -o save-web-check/saves.wasm
cp spikes/save-web/verify.mjs packages/game/browser/save-slots.mjs save-web-check/
cp "$CARROT_PACKAGES/javascript/browser/interop.mjs" save-web-check/
cd save-web-check
node --input-type=module <<'JS'
const keys = new Map();
globalThis.localStorage = {
  getItem: key => keys.get(String(key)) ?? null,
  setItem: (key, value) => keys.set(String(key), String(value)),
  removeItem: key => keys.delete(String(key)),
};
console.log(await (await import("./verify.mjs")).verify());
if (keys.size) throw new Error("fixture left data behind");
JS
```
