Original Sprout CC0-1.0, byte-for-byte copy of the bundled 424-byte triangle GLB in packages/asset_import/src/fixtures. Its license and reproducible generator are documented there.

`palette.png` is the original CC0-1.0 red/green/blue/transparent 2×2 PNG embedded in the separate rich GLB probe. Regenerate with `python -c "import runpy,pathlib; pathlib.Path('games/mesh-demo/src/fixtures/palette.png').write_bytes(runpy.run_path('spikes/gltf-materials/src/fixtures/make.py')['png']())"` at repository root; the probe also regenerates its two deterministic GLBs.
