# Embedded assets

Builds an original two-pixel texture, packs its dependency closure, then reads
the texture and source credit through an ID in a fresh store. No file IO,
window, GPU, editor or codecs are needed.

```sh
carrot run games/assets-demo --locked
carrot run games/assets-demo --locked --target wasm32-browser
```

Expected: `texture 2x1, alpha 255 / 128, credit Sprout asset demo`.
