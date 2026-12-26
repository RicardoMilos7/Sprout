# Sprout WebGPU sprite oracle

A small **real Carrot game renderer** on a browser canvas, not an animation drawn in JavaScript. The same `sprout_render2d` camera/batches as [the native demo](../sprites-demo/README.md) draw the scene. The official GPU package's browser adapter, device and map requests yield to JavaScript; `verify.mjs` only awaits tickets and compares the *presented* canvas.

1. Build the actual freestanding Wasm binary and its loader from the repository root:

   ```sh
   mkdir -p target/sprout-web
   carrot build games/sprites-web --locked --target wasm32-browser -o target/sprout-web/sprout.wasm
   cp games/sprites-web/index.html games/sprites-web/verify.mjs target/sprout-web/
   python3 -m http.server --bind 127.0.0.1 --directory target/sprout-web 8765
   ```

2. Visit `http://127.0.0.1:8765/` in a WebGPU browser. The canvas should show a green sprite and a pink overlay. A passing page says **512 exact pixels and canvas presentation; 512 canvas pixels within one code value**. A missing adapter or failed check is an error, not a pass. Browser localhost or HTTPS is required.

The Carrot code validates a WGSL material, installs a valid color edit, rejects a subsequent bad edit, then draws with the retained good material. A mapped GPU copy is compared against an independent sprite coverage calculation at all 512 RGBA8 pixels. The canvas is presented and JavaScript checks a real 2D canvas snapshot immediately, before the next frame can retire its drawing buffer. Tolerance for that display conversion is one code value/channel. The snapshot is *only* for the oracle. Game frames do not require reading pixels back.

This was exercised in Chrome for Testing 159 on Linux with a **SwiftShader software WebGPU adapter**, not a physical GPU. This is coverage for the sprite/material canvas path, not certification of every browser, a phone, all passes, 60 FPS, or an HTML Canvas 2D rendering fallback.

**Strict automated check** (Chrome and the wasm linker must be installed):

```sh
python3 games/sprites-web/check.py --chromium "$CHROMIUM"
python3 games/sprites-web/check.py --chromium "$CHROMIUM" --release
```

The repository browser workflow runs both configurations. Each command builds the standalone package with its own committed lock, waits for actual browser WebGPU completion and rejects absent adapters; a native workspace test cannot stand in for these JS exports.
