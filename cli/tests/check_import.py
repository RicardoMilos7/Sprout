#!/usr/bin/env python3
"""Actual CLI import of original sample assets and official media fixtures.

Uses an isolated project and independently verifies SPK1 bytes and integrity.
The CLI itself also reopens/mounts the product before atomic publication.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

EXE = str(Path(sys.argv[1]).resolve())
REPO = Path(__file__).resolve().parents[2]

def pack(path):
    raw = path.read_bytes()
    assert raw[:4] == b"SPK1" and hashlib.sha256(raw[:-32]).digest() == raw[-32:]
    count, = struct.unpack_from("<I",raw,4)
    offset = 8; entries=[]
    for _ in range(count):
        m,n = struct.unpack_from("<II",raw,offset); offset += 8
        sidecar=raw[offset:offset+m].decode(); offset+=m
        payload=raw[offset:offset+n]; offset+=n
        fields={line.split(" ",1)[0]:line.split(" ",1)[1] for line in sidecar.splitlines() if " " in line}
        entries.append((fields,payload))
    assert offset == len(raw)-32
    assert [r[0]["id"] for r in entries] == sorted(r[0]["id"] for r in entries)
    return entries

def sidecar(path, ident, kind, dep=None):
    text=f"sprout-meta 1\nid {ident}\nkind {kind}\nsource Sprout original fixture\nlicense CC0-1.0\n"
    if dep: text+=f"dep {dep}\n"
    Path(str(path)+".sproutmeta").write_text(text,encoding="utf-8")

def check(root, out, paths, authoring=(), success=True):
    cmd=[EXE,"import","--json","--project-root",str(root),"--output",out]
    for path in authoring: cmd+=["--authoring",path]
    cmd+=list(paths)
    proc=subprocess.run(cmd,capture_output=True,timeout=60)
    reply=json.loads(proc.stdout)
    assert (proc.returncode==0)==success,(proc.returncode,reply,proc.stderr)
    if success:
        file=root/out
        assert reply["output"]==out and reply["format"]=="SPK1"
        assert reply["bytes"]==file.stat().st_size and reply["sha256"]==hashlib.sha256(file.read_bytes()).hexdigest()
    else:
        assert reply["code"] and reply["location"] and reply["suggestion"]
    assert not list(root.glob(".sprout-staging-*"))
    return reply

with tempfile.TemporaryDirectory() as work:
    root=Path(work)/"project"; root.mkdir()
    (root/"carrot.toml").write_text('[package]\nname="import_probe"\nversion="0.1.0"\nedition="2027"\n')
    assets=root/"assets"; assets.mkdir()
    # Both original authored game inputs retain their real sidecars/IDs.
    sources=[
        REPO/"games/pong-desktop/src/art/court.srg",
        REPO/"games/platformer/src/art/pea-steps.course",
    ]
    for p in sources:
        shutil.copyfile(p,assets/p.name)
        shutil.copyfile(Path(str(p)+".sproutmeta"),assets/(p.name+".sproutmeta"))
    fixture=REPO/"packages/asset_import/src/fixtures"
    generated=[
        ("paddle.png","花.png","aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1","rgba8"),
        ("tick.wav","tick.wav","aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2","pcm16"),
        ("triangle.glb","triangle.glb","aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3","mesh"),
    ]
    for old,name,uid,kind in generated:
        shutil.copyfile(fixture/old,assets/name)
        sidecar(assets/name,uid,kind)
    scene=assets/"scene.json"
    scene.write_text('{"version":1,"world":"0000000000000001","entities":[]}',encoding="utf-8")
    sidecar(scene,"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa4","text")
    explicit=["assets/"+p.name for p in sources]+["assets/"+v[1] for v in generated]
    receipt=check(root,"first.spk",explicit,["assets/scene.json"])
    assert receipt["assets"]==6
    items={fields["id"]:(fields,data) for fields,data in pack(root/"first.spk")}
    assert items["5232b69a-dd05-47ab-9f60-b652c3a6edea"][1]==sources[0].read_bytes()
    # Text is cooked with LF; a Windows checkout may hold CRLF.
    assert items["a31860f7-cbe8-4caf-a12d-92ea0edd2eb1"][1]==sources[1].read_bytes().replace(b"\r\n",b"\n")
    png=items[generated[0][2]][1]
    assert png==b"SRG1"+struct.pack("<II",2,1)+bytes([255,0,0,255,0,255,32,128])
    pcm=items[generated[1][2]][1]
    assert pcm==b"SAU1"+struct.pack("<IIIhhhh",16000,1,4,0,16384,-32768,32767)
    mesh=items[generated[2][2]][1]
    assert mesh[:8]==b"SMH1"+struct.pack("<I",1) and len(mesh)==60
    assert items["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa4"][1].startswith(b"SAJ2\n")
    assert receipt["ids"]==sorted(items)
    check(root,"second.spk",list(reversed(explicit)),["assets/scene.json"])
    original=(root/"first.spk").read_bytes()
    assert original==(root/"second.spk").read_bytes()
    check(root,"first.spk",explicit,success=False)
    assert (root/"first.spk").read_bytes()==original
    # Invalid graph and output names never publish.
    (assets/"dependency.txt").write_text("data")
    sidecar(assets/"dependency.txt","bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1","text","cccccccc-cccc-4ccc-8ccc-ccccccccccc1")
    check(root,"missing.spk",["assets/dependency.txt"],success=False)
    check(root,"duplicate.spk",[explicit[0],explicit[0]],success=False)
    (assets/"bad.png").write_bytes(b"bad")
    sidecar(assets/"bad.png","bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2","rgba8")
    check(root,"bad.spk",["assets/bad.png"],success=False)
    check(root,"../escape.spk",explicit,success=False)
    check(root,"nested/escape.spk",explicit,success=False)
    check(root,"path.spk",["../outside"],success=False)
    for name in ["missing.spk","duplicate.spk","bad.spk","path.spk"]: assert not (root/name).exists()
    assert not (root.parent/"escape.spk").exists()
    outside=root.parent/"outside"; outside.write_text("outside-project")
    sidecar(outside,"bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb3","text")
    try:
        (assets/"alias").symlink_to(outside)
        (assets/"alias.sproutmeta").symlink_to(Path(str(outside)+".sproutmeta"))
        (root/"dangling.spk").symlink_to(root.parent/"not-created")
    except OSError as e:
        print("symlink creation not permitted on this host:", type(e).__name__)
    else:
        check(root,"alias.spk",["assets/alias"],success=False)
        check(root,"dangling.spk",explicit,success=False)
        assert not (root.parent/"not-created").exists()
        # A normal source cannot be paired with an external sidecar.
        (assets/"linked-meta").write_text("local")
        (assets/"linked-meta.sproutmeta").symlink_to(Path(str(outside)+".sproutmeta"))
        check(root,"meta-alias.spk",["assets/linked-meta"],success=False)
        assert outside.read_text()=="outside-project"
print("SPK1 import: six real assets, exact RGBA8/PCM/GLB/authoring types, deterministic binary output, graph/path/no-clobber failures")
