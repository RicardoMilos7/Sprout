#!/usr/bin/env python3
"""Valid CC0 glTF fixture with five independently authored material UV sets."""
import json
from pathlib import Path
import struct

root = Path(__file__).parent / "upstream"
original = (root / "material-extensions.glb").read_bytes()
length, _ = struct.unpack_from("<II", original, 12)
doc = json.loads(original[20:20+length])
binary = bytearray(original[28+length:])
prim = doc["meshes"][0]["primitives"][0]
for index, coords in enumerate((
        (0.25, 0.125, 0.75, 0.125, 0.25, 0.875),
        (0.125, 0.25, 0.875, 0.25, 0.125, 0.75),
        (0.375, 0.5, 0.625, 0.5, 0.375, 0.75),
        (0.5, 0.25, 0.75, 0.25, 0.5, 0.5)), 1):
    while len(binary) % 4:
        binary.append(0)
    view = len(doc["bufferViews"])
    doc["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": 24})
    binary += struct.pack("<6f", *coords)
    accessor = len(doc["accessors"])
    doc["accessors"].append({"bufferView": view, "componentType": 5126, "count": 3, "type": "VEC2"})
    prim["attributes"][f"TEXCOORD_{index}"] = accessor
material = doc["materials"][0]
material["normalTexture"]["texCoord"] = 2
material["occlusionTexture"]["texCoord"] = 3
material["emissiveTexture"]["texCoord"] = 4
doc["buffers"][0]["byteLength"] = len(binary)
encoded = json.dumps(doc, separators=(",", ":"), ensure_ascii=True).encode()
encoded += b" " * (-len(encoded) % 4)
data = struct.pack("<4sII", b"glTF", 2, 28+len(encoded)+len(binary))
data += struct.pack("<I4s", len(encoded), b"JSON") + encoded
data += struct.pack("<I4s", len(binary), b"BIN\0") + binary
(root / "distinct-uv.glb").write_bytes(data)
