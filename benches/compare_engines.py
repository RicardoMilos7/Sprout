#!/usr/bin/env python3
"""Run like scenes in Sprout, Godot and Bevy on this machine, in turns.

  compare_engines.py --machine-id NAME --out FILE [--table FILE] [--godot PROGRAM] [--rounds N] [--only SCENE ...]

The Godot and Bevy scenes in benches/engines are written from the numbers in Sprout's benchmarks. The engines take
turns in every round, so that other work on the computer falls on each of them. Needs Godot 4.8 and cargo.

A Sprout frame is timed until the graphics card has finished it, with nothing overlapping. Godot and Bevy are timed
from the start of one frame to the start of the next, where the processor can already prepare the following one.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile

import budgets
from budgets import EXE, ROOT, Bench, ran, summary

HERE = ROOT / "benches/engines"
# Scene, words, and which engines have it.
SCENES = [
    ("sprites", "100,000 sprites, all changed in each frame", ("sprout", "godot", "bevy")),
    ("sprites-still", "The same sprites, nothing changed", ("bevy",)),
    ("night", "10,000 boxes, 1,000 moving lights, 8 with shadows", ("sprout", "godot", "bevy")),
    ("bodies3d", "1,000 awake 3D bodies, one step", ("sprout", "godot")),
    ("bodies2d", "5,000 awake 2D bodies, one step", ("sprout", "godot")),
    ("entities", "Move 100,000 entities in one system", ("sprout", "bevy")),
]
NAMES = {"sprout": "Sprout", "godot": "Godot", "bevy": "Bevy"}
OURS = {"sprites": "sprites", "night": "lights", "bodies3d": "bodies_3d", "bodies2d": "bodies_2d", "entities": "entities"}


def theirs(engine, program, scene, frames, work, picture):
    out = work / "theirs.txt"
    out.unlink(missing_ok=True)
    tail = [scene, frames, out] + ([picture] if picture else [])
    if engine == "godot":
        mode = ["--headless", "--fixed-fps", "60"] if scene.startswith("bodies") else ["--disable-vsync"]
        ran([program, "--path", HERE / "godot", *mode, "--", *tail])
    else:
        ran([program, *tail])
    return [float(t) / 1000 for t in out.read_text().split()]


def table(receipt):
    out = ["| Scene | Engine | Median, ms | p99 | p99.9 | Worst | Over 16.7 ms |", "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for scene, words, engines in SCENES:
        for i, engine in enumerate(e for e in engines if e in receipt["times_ms"].get(scene, {})):
            r = receipt["times_ms"][scene][engine]
            more = f"{r['p99.9']:.2f}" if "p99.9" in r else "–"
            out.append(f"| {'' if i else words} | {NAMES[engine]} | {r['p50']:.2f} | {r['p99']:.2f} | {more} | {r['worst']:.2f} "
                       f"| {r['missed']} of {r['samples']:,} |")
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--machine-id", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--table", type=Path)
    parser.add_argument("--godot", default="godot")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--frames", type=int, default=600)
    parser.add_argument("--pictures", type=Path, help="a folder for the last picture of each drawn scene")
    parser.add_argument("--only", nargs="+", choices=[s[0] for s in SCENES])
    args = parser.parse_args()
    exe, identity = budgets.compiler()
    if args.pictures:
        args.pictures = args.pictures.resolve()
        args.pictures.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sprout-engines-", ignore_cleanup_errors=True) as tmp:
        work = Path(tmp).resolve()
        needed = ("sprites", "meshes", "physics", "stage")
        bins = {name: work / (name + EXE) for name in needed}
        for name in needed:
            ran([exe, "build", budgets.PACKAGES[name], "--release", "--locked", "-o", bins[name]], timeout=1800)
        ran(["cargo", "build", "--release", "--locked", "--manifest-path", HERE / "bevy/Cargo.toml"], timeout=3600)
        home = Path(os.environ.get("CARGO_TARGET_DIR", HERE / "bevy/target"))
        programs = {"godot": args.godot, "bevy": home / ("release/sprout-compare-bevy" + EXE)}
        # The first start makes Godot's import folder.
        ran([args.godot, "--headless", "--path", HERE / "godot", "--import"])
        receipt = {"schema": 1, "machine_id": args.machine_id, "system": [platform.system(), platform.release(), platform.machine()],
                   "versions": {"carrot": identity, "godot": ran([args.godot, "--version"]).strip(), "bevy": "0.20.1",
                                "rustc": ran(["rustc", "--version"]).strip()},
                   "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                   "settings": {"rounds": args.rounds, "frames": args.frames, "resolution": "1920x1080"}, "times_ms": {}, "raw_ms": {}}
        bench = Bench(bins, work, args.frames)
        for turn in range(args.rounds):
            for scene, _, engines in SCENES:
                if args.only and scene not in args.only:
                    continue
                kept = receipt["raw_ms"].setdefault(scene, {})
                for engine in engines[turn % len(engines):] + engines[:turn % len(engines)]:
                    # A Bevy frame takes about 90 ms when every sprite changes.
                    frames = min(args.frames, 120) if (scene, engine) == ("sprites", "bevy") else args.frames
                    picture = args.pictures / f"{scene}-{engine}.png" if args.pictures and scene in ("sprites", "night") else None
                    raw = getattr(bench, OURS[scene])() if engine == "sprout" else theirs(engine, programs[engine], scene, frames, work, picture)
                    kept.setdefault(engine, []).append(raw)
                    print(f"round {turn + 1} {scene} {engine}: median {summary(raw, budgets.FRAME)['p50']:.2f} ms", flush=True)
    for scene, kept in receipt["raw_ms"].items():
        receipt["times_ms"][scene] = {e: summary([t for one in rounds for t in one], budgets.FRAME) for e, rounds in kept.items()}
    args.out.write_text(json.dumps(receipt, separators=(",", ":")) + "\n", encoding="utf-8")
    text = table(receipt)
    if args.table:
        args.table.write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
