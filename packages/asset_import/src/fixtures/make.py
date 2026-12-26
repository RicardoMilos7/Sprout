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
