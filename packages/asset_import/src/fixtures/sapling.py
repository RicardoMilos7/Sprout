"""Rebuild sapling.glb: an original CC0 character that uses every kind of glTF animation.

A stem of three joints with mixed weights, two leaves with a morph target, and a hat that is
an ordinary mesh hanging on the last joint below a node with a matrix. Three clips:
Sway (linear rotations), Hop (cubic translation, stepped scale and morph weights) and
Wave (a cubic rotation). No external dependencies.
"""
import json
import math
from pathlib import Path
import struct

SIDES, RINGS, JOINT = 10, 13, 0.4


def quat(axis, degrees):
    half = math.radians(degrees) / 2
    return [a * math.sin(half) for a in axis] + [math.cos(half)]


class File:
    def __init__(self):
        self.views, self.accessors, self.data = [], [], bytearray()

    def add(self, kind, rows, code="f", component=5126, bounds=False):
        flat = [x for row in rows for x in (row if isinstance(row, (list, tuple)) else [row])]
        raw = struct.pack(f"<{len(flat)}{code}", *flat)
        self.views.append(dict(buffer=0, byteOffset=len(self.data), byteLength=len(raw)))
        self.data += raw + bytes(-len(raw) % 4)
        out = dict(bufferView=len(self.views) - 1, componentType=component, type=kind, count=len(rows))
        if bounds:
            # Limits must be what a reader of 32-bit floats finds.
            rows = [row if isinstance(row, (list, tuple)) else [row] for row in rows]
            small = [[struct.unpack("<f", struct.pack("<f", x))[0] for x in row] for row in rows]
            out |= dict(min=[min(c) for c in zip(*small)], max=[max(c) for c in zip(*small)])
        self.accessors.append(out)
        return len(self.accessors) - 1


def stem():
    """A tapering tube along +Y. Weights blend between the joints at y = 0, 0.4 and 0.8."""
    points, normals, joints, weights, faces = [], [], [], [], []
    for ring in range(RINGS):
        y = 1.2 * ring / (RINGS - 1)
        radius = 0.13 - 0.055 * y / 1.2
        place = min(max((y - 0.2) / JOINT, 0.0), 2.0)
        low = min(int(place), 1)
        share = place - low
        for side in range(SIDES):
            a = 2 * math.pi * side / SIDES
            points.append([radius * math.cos(a), y, radius * math.sin(a)])
            normals.append([math.cos(a), 0.0, math.sin(a)])
            joints.append([low, low + 1, 0, 0])
            weights.append([1 - share, share, 0.0, 0.0])
    for ring in range(RINGS - 1):
        for side in range(SIDES):
            a, b = ring * SIDES + side, ring * SIDES + (side + 1) % SIDES
            faces += [a, a + SIDES, b, b, a + SIDES, b + SIDES]
    return points, normals, joints, weights, faces


def leaves():
    """Two flat leaves at the middle joint. The morph target spreads and lifts their tips."""
    points, moved, joints, weights, faces = [], [], [], [], []
    for sign in (1, -1):
        base = len(points)
        shape = [(0.05, 0.62, 0.0), (0.3, 0.72, 0.13), (0.3, 0.72, -0.13), (0.62, 0.74, 0.0)]
        lift = [(0, 0, 0), (0, 0.06, 0.05), (0, 0.06, -0.05), (0.08, 0.24, 0)]
        for (x, y, z), (dx, dy, dz) in zip(shape, lift):
            points.append([sign * x, y, z])
            moved.append([sign * dx, dy, dz])
            joints.append([1, 0, 0, 0])
            weights.append([1.0, 0.0, 0.0, 0.0])
        up = [0, 1, 2, 1, 3, 2] if sign > 0 else [0, 2, 1, 1, 2, 3]
        faces += [base + i for i in up]
    return points, moved, joints, weights, faces


def hat():
    """An eight-sided cone, without normals: a reader makes flat ones."""
    points = [[0.0, 0.34, 0.0]] + [[0.24 * math.cos(math.pi * i / 4), 0.0, 0.24 * math.sin(math.pi * i / 4)]
                                   for i in range(8)]
    faces = []
    for i in range(8):
        a, b = 1 + i, 1 + (i + 1) % 8
        faces += [0, b, a]
        if 0 < i < 7:
            faces += [1, a, b]
    return points, faces


def build():
    f = File()
    p, n, j, w, i = stem()
    tube = dict(material=0, indices=f.add("SCALAR", i, "H", 5123), attributes=dict(
        POSITION=f.add("VEC3", p, bounds=True), NORMAL=f.add("VEC3", n),
        JOINTS_0=f.add("VEC4", j, "B", 5121), WEIGHTS_0=f.add("VEC4", w)))
    p, m, j, w, i = leaves()
    pair = dict(material=1, indices=f.add("SCALAR", i, "H", 5123), attributes=dict(
        POSITION=f.add("VEC3", p, bounds=True), JOINTS_0=f.add("VEC4", j, "B", 5121),
        WEIGHTS_0=f.add("VEC4", w)), targets=[dict(POSITION=f.add("VEC3", m, bounds=True))])
    p, i = hat()
    cone = dict(material=2, indices=f.add("SCALAR", i, "H", 5123),
                attributes=dict(POSITION=f.add("VEC3", p, bounds=True)))
    # The joints stand still at y = 0, 0.4 and 0.8, so their inverse binds move back down.
    inverse = f.add("MAT4", [[1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, -JOINT * k, 0, 1] for k in range(3)])
    nodes = [
        dict(name="Sapling", children=[1, 4, 5]),
        dict(name="Root", children=[2]),
        dict(name="Middle", translation=[0, JOINT, 0], children=[3]),
        dict(name="Top", translation=[0, JOINT, 0], children=[6]),
        dict(name="Stem", mesh=0, skin=0),
        dict(name="Leaves", mesh=1, skin=0),
        # A quarter turn about Y and a lift, written as a matrix.
        dict(name="Hatstand", matrix=[0, 0, -1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0.4, 0, 1], children=[7]),
        dict(name="Hat", mesh=2),
    ]
    times = lambda *t: f.add("SCALAR", list(t), bounds=True)
    z = (0, 0, 1)

    def clip(name, *tracks):
        samplers = [dict(input=t, output=o, interpolation=how) for t, o, how, _, _ in tracks]
        channels = [dict(sampler=k, target=dict(node=node, path=path))
                    for k, (_, _, _, node, path) in enumerate(tracks)]
        return dict(name=name, samplers=samplers, channels=channels)

    slow = times(0, 0.5, 1, 1.5, 2)
    bend = lambda size: f.add("VEC4", [quat(z, a) for a in (0, size, 0, -size, 0)])
    sway = clip("Sway", (slow, bend(7), "LINEAR", 1, "rotation"), (slow, bend(10), "LINEAR", 2, "rotation"),
                (slow, bend(13), "LINEAR", 3, "rotation"))
    beat = times(0, 0.3, 0.6, 0.9)
    # In-tangent, value, out-tangent for each key: up with a steep start, down again.
    arc = f.add("VEC3", [[0, 0, 0], [0, 0, 0], [0, 4, 0], [0, 0, 0], [0, 0.6, 0], [0, 0, 0],
                         [0, -4, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0]])
    squash = f.add("VEC3", [[1, 1, 1], [0.9, 1.15, 0.9], [1.15, 0.8, 1.15], [1, 1, 1]])
    spread = f.add("SCALAR", [0.0, 1.0, 0.25, 0.0])
    hop = clip("Hop", (beat, arc, "CUBICSPLINE", 0, "translation"), (beat, squash, "STEP", 1, "scale"),
               (beat, spread, "LINEAR", 5, "weights"))
    rest, over = quat(z, 0), quat(z, -70)
    third = times(0, 0.5, 1)
    turn = f.add("VEC4", [[0] * 4, rest, [0] * 4, [0] * 4, over, [0] * 4, [0] * 4, rest, [0] * 4])
    wave = clip("Wave", (third, turn, "CUBICSPLINE", 3, "rotation"))
    paint = lambda r, g, b: dict(pbrMetallicRoughness=dict(baseColorFactor=[r, g, b, 1], metallicFactor=0,
                                                           roughnessFactor=0.8))
    doc = dict(asset=dict(version="2.0", generator="Sprout sapling.py"), scene=0, scenes=[dict(nodes=[0])],
               nodes=nodes, skins=[dict(name="Stem", joints=[1, 2, 3], skeleton=1, inverseBindMatrices=inverse)],
               meshes=[dict(name="Stem", primitives=[tube]), dict(name="Leaves", primitives=[pair], weights=[0]),
                       dict(name="Hat", primitives=[cone])],
               materials=[paint(0.22, 0.5, 0.16), paint(0.35, 0.75, 0.2) | dict(doubleSided=True),
                          paint(0.8, 0.25, 0.12)],
               animations=[sway, hop, wave], buffers=[dict(byteLength=len(f.data))], bufferViews=f.views,
               accessors=f.accessors)
    head = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    head += b" " * (-len(head) % 4)
    return (struct.pack("<4sII", b"glTF", 2, 28 + len(head) + len(f.data)) + struct.pack("<I4s", len(head), b"JSON")
            + head + struct.pack("<I4s", len(f.data), b"BIN\0") + bytes(f.data))


if __name__ == "__main__":
    (Path(__file__).parent / "sapling.glb").write_bytes(build())
