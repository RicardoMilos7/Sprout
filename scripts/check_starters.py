#!/usr/bin/env python3
"""Create unmodified Project Hub starters outside the source tree and beat them
through the game runner. No window is needed; this is a gameplay, not a GPU test.
Use the same pinned compiler and Jolt link setup as the Exported games workflow.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STARTERS = ("platformer", "top-down", "third-person", "empty")


def run(argv, cwd, ok=True, timeout=900):
    child = subprocess.run(list(map(str, argv)), cwd=cwd, capture_output=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
    if (child.returncode == 0) != ok:
        raise RuntimeError(f"{argv!r}: exit {child.returncode}\n{child.stdout[-2500:]}\n{child.stderr[-3500:]}")
    return child.stdout


def play(sprout, carrot, parent, kinds):
    route = parent / ("play-physics.exe" if os.name == "nt" else "play-physics")
    if set(kinds) & {"platformer", "third-person"}:
        run([carrot, "build", "packages/script_host", "--example", "play_physics",
             "--locked", "--offline", "-o", route], ROOT)
    for i, kind in enumerate(kinds):
        # Deliberately not named after a sample, inside the engine, or the cwd
        # of Studio. Source and engine paths may contain spaces.
        name = f"my_game_{i}"
        target = parent / name
        command = [sprout, "game", "new", name, "--starter", kind, "--engine", ROOT, "--json"]
        made = json.loads(run(command, parent))
        assert made["ready"] and made["project"] == name, made
        assert (parent / made["scene"]).is_file()
        settings = json.loads((target / "game.sprout.json").read_text(encoding="utf-8"))
        assert settings["title"] == name
        assert settings["view"] == ("3d" if kind == "third-person" else "2d")
        # No hard-coded sample path or overwritten user files.
        before = {p.relative_to(target): p.read_bytes() for p in target.rglob("*") if p.is_file()}
        run(command, parent, ok=False)
        assert before == {p.relative_to(target): p.read_bytes() for p in target.rglob("*") if p.is_file()}
        if kind in {"platformer", "third-person"}:
            body = run([route, target], parent)
            assert "played to its end" in body, body
            print(f"{kind}: {body.strip().splitlines()[-1]}", flush=True)
        else:
            frames = 120 if kind == "top-down" else 4
            out = run([sprout, "game", "run", target, "--frames", frames, "--stick", "1,0", "--json"], parent)
            events = [json.loads(line) for line in out.splitlines()]
            end = events[-1]["end"]
            logs = [event["log"]["text"] for event in events if "log" in event]
            if kind == "top-down":
                values = {row["name"]: row["value"] for row in end["values"]}
                assert values["Score.seeds"] == 2 and any("escaped after" in msg for msg in logs), (values, logs)
            else:
                assert not end["bodies"] and logs.count("The empty game is ready.") == 1, (end, logs)
            print(f"{kind}: ran {frames} frames, {len(end['bodies'])} bodies, objective verified", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sprout", type=Path, help="built Sprout CLI executable")
    parser.add_argument("--carrot", default=os.environ.get("CARROT_BIN", "carrot"))
    parser.add_argument("--only", choices=STARTERS, action="append", help="test one starter (repeatable)")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="sprout starter games ") as clean:
        play(args.sprout.resolve(strict=True), args.carrot, Path(clean).resolve(), args.only or STARTERS)
