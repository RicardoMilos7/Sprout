# Save and continue in a browser

`App.for_game("org.example.orchard")` selects Sprout's browser adapter on
`wasm32-browser`. Game code still uses `Commands.save_slot("checkpoint")`,
`load_slot`, `save_settings` and `load_settings`; it cannot read arbitrary keys
or another game's data. The page owner must explicitly grant storage and use the
same stable namespace as the game. No module accesses ambient storage on load.

Copy `packages/game/browser/save-slots.mjs` and the official Carrot adapters
`packages/javascript/browser/{interop,bulk}.mjs` alongside the browser build.
The generated `my-game.mjs` provides `instantiate`:

```js
import {instantiate} from './my-game.mjs';
import {gameSaveFunctions} from './save-slots.mjs';
import {textFunction} from './interop.mjs';
import {bulkFunctions} from './bulk.mjs';

const functions = gameSaveFunctions('org.example.orchard', localStorage, textFunction, bulkFunctions);
const game = await instantiate(undefined, {functions});
// Mount and run the game as usual.
```

Saves and settings occupy separate keys under `sprout/slots/v1/<game>/` for
this web origin and browser profile. A write uses one `Storage.setItem`, so a
quota failure cannot partially replace the previous value. Multipart
transfers accept up to **8 MiB of UTF-8 per slot**, in chunks of at most
256 KiB. Each host callback remains below Carrot's 1 MiB message limit. The
complete UTF-8 value is decoded and published only after every chunk was
acknowledged. Abandoned or malformed transfers cancel without publication.
The origin's actual storage quota may be smaller than the transport cap.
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
a stale index checksum is rejected. A separate bounded in-memory storage
fixture writes and restores a 2 MiB Unicode resource across new Wasm
instances, exercises the full multipart protocol, checks cancellation and
quota release, and rejects oversized and cross-game values. The large
fixture deliberately uses memory storage rather than assuming an origin
quota. The browser profile, page, and compiled output are temporary.

The adapter retains the exact original key scheme and small legacy text
capabilities for older hosts/guests. The ordinary browser save API still
provides read/write, not an atomic multi-key catalog rename: native slot menu
operations require a custom host-backed store with those semantics.
Multipart transfer does not make Web Storage asynchronous or extend its
durability guarantees. Very large campaign storage beyond the slot cap
would need a distinct transactional storage design.

The Node command below runs the compiled guest and the official host
adapter using an isolated Storage-shaped in-memory host. It checks the
same protocol and persistence semantics without claiming browser-origin
storage. The Chromium command above exercises an actual browser.

To run the portable runtime check:

```sh
mkdir -p save-web-check
carrot build spikes/save-web --locked --offline --target wasm32-browser --release -j1 -o save-web-check/saves.wasm
cp spikes/save-web/verify.mjs packages/game/browser/save-slots.mjs save-web-check/
cp "$CARROT_PACKAGES/javascript/browser/"{interop,bulk}.mjs save-web-check/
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
