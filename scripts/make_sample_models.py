"""Writes the sample 3D models and material pictures used by games/room-demo and
by the tests of packages/player. Everything is drawn here, from numbers alone, so
the files have no other source or author. Running it again gives the same bytes.

    python scripts/make_sample_models.py
"""
import json
import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIDE = 64


def png(pixel, side=SIDE):
    """An RGB picture; `pixel(x, y)` gives three numbers from 0 to 1."""
    rows = bytearray()
    for y in range(side):
        rows.append(0)
        for x in range(side):
            rows += bytes(max(0, min(255, round(c * 255))) for c in pixel(x, y))

    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    head = struct.pack(">IIBBBBB", side, side, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", head)
        + chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + chunk(b"IEND", b"")
    )


def noise(x, y, salt=0):
    n = (x * 374761393 + y * 668265263 + salt * 2147483647) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535


def normals(height, strength):
    """A normal map of a height field that repeats, +Y towards the top."""

    def pixel(x, y):
        dx = height((x + 1) % SIDE, y) - height((x - 1) % SIDE, y)
        dy = height(x, (y - 1) % SIDE) - height(x, (y + 1) % SIDE)
        n = (-dx * strength, -dy * strength, 1.0)
        size = math.sqrt(sum(c * c for c in n))
        return tuple(c / size * 0.5 + 0.5 for c in n)

    return png(pixel)


# A wooden crate side: a frame of metal around planks.
def framed(x, y):
    return min(x, y, SIDE - 1 - x, SIDE - 1 - y) < 7


def crate_height(x, y):
    if framed(x, y):
        return 1.0
    return 0.15 if y % 10 < 1 else 0.55


def crate_color(x, y):
    grain = 0.85 + 0.15 * noise(x // 6, y) - (0.45 if y % 10 < 1 and not framed(x, y) else 0)
    base = (0.62, 0.66, 0.70) if framed(x, y) else (0.66, 0.43, 0.22)
    return tuple(c * grain for c in base)


def crate_surface(x, y):
    # glTF: roughness in green, metal in blue.
    return (1.0, 0.35, 1.0) if framed(x, y) else (1.0, 0.85, 0.0)


# A lamp face: bright bars behind a dark grille.
def lamp_light(x, y):
    lit = not framed(x, y) and (x // 5) % 2 == 0
    return (1.0, 0.72, 0.30) if lit else (0.0, 0.0, 0.0)


def lamp_color(x, y):
    return (0.95, 0.75, 0.45) if any(lamp_light(x, y)) else (0.12, 0.12, 0.14)


# Bricks for a `Material` on a shape.
def brick(x, y):
    row = y // 16
    return (x + (row % 2) * 16) % 32, y % 16, ((x + (row % 2) * 16) % SIDE) // 32 + row * 7


def brick_height(x, y):
    u, v, _ = brick(x, y)
    return 0.0 if u < 2 or v < 2 else 0.8 + 0.2 * noise(x, y, 3)


def brick_color(x, y):
    u, v, n = brick(x, y)
    if u < 2 or v < 2:
        return (0.55, 0.53, 0.50)
    tone = 0.8 + 0.2 * noise(n, 5) + 0.08 * noise(x, y, 1)
    return (0.66 * tone, 0.30 * tone, 0.22 * tone)


def brick_surface(x, y):
    u, v, _ = brick(x, y)
    return (1.0, 0.95 if u < 2 or v < 2 else 0.6, 0.0)


SIDES = [((1, 0, 0), (0, 0, -1)), ((-1, 0, 0), (0, 0, 1)), ((0, 1, 0), (1, 0, 0)),
         ((0, -1, 0), (1, 0, 0)), ((0, 0, 1), (1, 0, 0)), ((0, 0, -1), (-1, 0, 0))]


def box(faces, half):
    """Positions, normals, UVs and indices of some sides of a box."""
    out = ([], [], [], [])
    for n, right in faces:
        up = tuple(n[(i + 1) % 3] * right[(i + 2) % 3] - n[(i + 2) % 3] * right[(i + 1) % 3] for i in range(3))
        base = len(out[0])
        for u, v in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
            out[0].append(tuple((n[i] + right[i] * u + up[i] * v) * half[i] for i in range(3)))
            out[1].append(n)
            out[2].append(((u + 1) / 2, (1 - v) / 2))
        out[3].extend(base + i for i in (0, 1, 2, 0, 2, 3))
    return out


def glb(parts, materials, pictures):
    """`parts` are (geometry, material)."""
    blob = bytearray()
    views, accessors, primitives = [], [], []

    def view(data):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
        blob.extend(data)
        return len(views) - 1

    for (points, facing, uvs, order), material in parts:
        names = {}
        for name, rows, kind in [("POSITION", points, "VEC3"), ("NORMAL", facing, "VEC3"), ("TEXCOORD_0", uvs, "VEC2")]:
            data = b"".join(struct.pack("<%df" % len(row), *row) for row in rows)
            entry = {"bufferView": view(data), "componentType": 5126, "count": len(rows), "type": kind}
            if name == "POSITION":
                entry["min"] = [min(p[i] for p in rows) for i in range(3)]
                entry["max"] = [max(p[i] for p in rows) for i in range(3)]
            accessors.append(entry)
            names[name] = len(accessors) - 1
        accessors.append({"bufferView": view(struct.pack("<%dH" % len(order), *order)), "componentType": 5123,
                          "count": len(order), "type": "SCALAR"})
        primitives.append({"attributes": names, "indices": len(accessors) - 1, "material": material})
    images = [{"bufferView": view(p), "mimeType": "image/png"} for p in pictures]
    while len(blob) % 4:
        blob.append(0)
    doc = {
        "asset": {"version": "2.0", "generator": "scripts/make_sample_models.py"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}], "meshes": [{"primitives": primitives}],
        "materials": materials, "images": images, "samplers": [{"magFilter": 9729, "minFilter": 9987}],
        "textures": [{"source": i, "sampler": 0} for i in range(len(images))],
        "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
    }
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    total = 12 + 8 + len(text) + 8 + len(blob)
    return (struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(text), b"JSON") + text
            + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))


def crate(lamp):
    materials = [{
        "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicRoughnessTexture": {"index": 1},
                                 "metallicFactor": 1, "roughnessFactor": 1},
        "normalTexture": {"index": 2},
    }]
    pictures = [png(crate_color), png(crate_surface), normals(crate_height, 1.2)]
    half = (0.5, 0.5, 0.5)
    if not lamp:
        return glb([(box(SIDES, half), 0)], materials, pictures)
    materials.append({
        "pbrMetallicRoughness": {"baseColorTexture": {"index": 3}, "metallicFactor": 0, "roughnessFactor": 0.5},
        "emissiveTexture": {"index": 4}, "emissiveFactor": [1, 1, 1],
    })
    pictures += [png(lamp_color), png(lamp_light)]
    wood = [s for s in SIDES if s[0][1] != 0]
    bright = [s for s in SIDES if s[0][1] == 0]
    return glb([(box(wood, half), 0), (box(bright, half), 1)], materials, pictures)


def main():
    art = ROOT / "games/room-demo/art"
    art.mkdir(parents=True, exist_ok=True)
    fixtures = ROOT / "packages/player/src/fixtures"
    fixtures.mkdir(parents=True, exist_ok=True)
    (fixtures / "crate.glb").write_bytes(crate(False))
    (art / "crate.glb").write_bytes(crate(False))
    (art / "lamp.glb").write_bytes(crate(True))
    (art / "bricks.png").write_bytes(png(brick_color))
    (art / "bricks_surface.png").write_bytes(png(brick_surface))
    (art / "bricks_normal.png").write_bytes(normals(brick_height, 1.0))


if __name__ == "__main__":
    main()
