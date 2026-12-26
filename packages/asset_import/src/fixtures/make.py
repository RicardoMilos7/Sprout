"""Generate Sprout's original tiny PNG, WAV and GLB fixtures with the standard library."""
from pathlib import Path
import json
import struct
import wave
import zlib

root = Path(__file__).parent
def png_chunk(tag, body):
    return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))

ihdr = struct.pack(">IIBBBBB", 2, 1, 8, 6, 0, 0, 0)
# Second original version exercises hot reload of real source pixels.
for name, red in [("paddle.png", 255), ("paddle-edited.png", 23)]:
    row = bytes([0, red, 0, 0, 255, 0, 255, 32, 128])
    (root / name).write_bytes(b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr)
                             + png_chunk(b"IDAT", zlib.compress(row, 9)) + png_chunk(b"IEND", b""))
with wave.open(str(root / "tick.wav"), "wb") as file:
    file.setnchannels(1)
    file.setsampwidth(2)
    file.setframerate(16000)
    file.writeframes(struct.pack("<4h", 0, 16384, -32768, 32767))

tri = struct.pack("<9f", 0,0,0, 1,0,0, 0,1,0)
doc = {"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0}],
       "meshes":[{"primitives":[{"attributes":{"POSITION":0},"mode":4}]}],
       "buffers":[{"byteLength":len(tri)}],
       "bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":len(tri)}],
       "accessors":[{"bufferView":0,"byteOffset":0,"componentType":5126,"count":3,"type":"VEC3",
                     "min":[0,0,0],"max":[1,1,0]}]}
meta = json.dumps(doc, separators=(",",":")).encode()
meta += b" " * (-len(meta) % 4)
total = 12 + 8 + len(meta) + 8 + len(tri)
(root / "triangle.glb").write_bytes(struct.pack("<4sII",b"glTF",2,total)
                                   + struct.pack("<I4s",len(meta),b"JSON") + meta
                                   + struct.pack("<I4s",len(tri),b"BIN\0") + tri)

# Two placements of one textured, cut-out quad (the second mirrored and squeezed)
# and a bare triangle with neither normals nor a material.
pixels = bytes([0, 255,0,0,255, 0,255,0,255, 0, 0,0,255,255, 0,0,0,0])
picture = (b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 6, 0, 0, 0))
           + png_chunk(b"IDAT", zlib.compress(pixels, 9)) + png_chunk(b"IEND", b""))
streams = [
    struct.pack("<12f", 0,0,0, 1,0,0, 0,1,0, 1,1,0),
    struct.pack("<12f", *[0.6,0,0.8] * 4),
    struct.pack("<16f", *[0.8,0,-0.6,1] * 4),
    struct.pack("<8f", 0,1, 1,1, 0,0, 1,0),
    struct.pack("<6H", 0,1,2, 3,2,1),
    struct.pack("<9f", 0,-1,0, 1,-1,0, 0,0,0),
    picture,
]
views, blob = [], b""
for data in streams:
    views.append({"buffer":0,"byteOffset":len(blob),"byteLength":len(data)})
    blob += data + bytes(-len(data) % 4)
def accessor(view, count, kind, component=5126, **extra):
    return {"bufferView":view,"componentType":component,"count":count,"type":kind,**extra}
doc = {"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0,1,2]}],
       "nodes":[{"mesh":0,"translation":[-1,0,0]},
                {"mesh":0,"translation":[0.5,0,0],"scale":[-0.5,1,1]},{"mesh":1}],
       "meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TANGENT":2,"TEXCOORD_0":3},
                                 "indices":4,"material":0}]},
                 {"primitives":[{"attributes":{"POSITION":5}}]}],
       "materials":[{"pbrMetallicRoughness":{"baseColorFactor":[1,1,1,1],"metallicFactor":0.1,
                         "roughnessFactor":0.7,"baseColorTexture":{"index":0}},
                     "occlusionTexture":{"index":0,"strength":0.5},
                     "alphaMode":"MASK","alphaCutoff":0.25}],
       "textures":[{"source":0,"sampler":0}],"images":[{"bufferView":6,"mimeType":"image/png"}],
       "samplers":[{"magFilter":9728,"minFilter":9728,"wrapS":33071,"wrapT":33648}],
       "buffers":[{"byteLength":len(blob)}],"bufferViews":views,
       "accessors":[accessor(0,4,"VEC3",min=[0,0,0],max=[1,1,0]),accessor(1,4,"VEC3"),accessor(2,4,"VEC4"),
                    accessor(3,4,"VEC2"),accessor(4,6,"SCALAR",5123),
                    accessor(5,3,"VEC3",min=[0,-1,0],max=[1,0,0])]}
meta = json.dumps(doc, separators=(",",":")).encode()
meta += b" " * (-len(meta) % 4)
(root / "model.glb").write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(meta) + len(blob))
                                 + struct.pack("<I4s", len(meta), b"JSON") + meta
                                 + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
