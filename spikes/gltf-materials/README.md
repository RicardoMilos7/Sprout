# Authored glTF attributes: checked against the official package

[Carrot #2129](https://github.com/RicardoMilos7/carrot/issues/2129) is resolved: `gltf.load_model` returns indices,
normals, tangents, UV sets, materials, samplers and embedded images. This spike used to report a rejection. It now
checks the values that Sprout's importer depends on:

```sh
python3 spikes/gltf-materials/src/fixtures/make.py  # optional, reproduces both original CC0 GLBs
carrot run spikes/gltf-materials --locked
```

```text
rich GLB: 3 vertices, normals, UVs, material and 76 embedded PNG bytes match
```

The 524-byte control has positions only, so it must report no normals, UVs or images. The 1,144-byte file adds three
+Y normals, three UVs, a nearest/clamp sampler and an embedded 2×2 PNG. The older flattened `gltf.load` still refuses
that file, because its result cannot hold those attributes. The engine import built on this is in
[sprout_asset_import](../../packages/asset_import/README.md).
