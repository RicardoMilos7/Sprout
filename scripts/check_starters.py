#!/usr/bin/env python3
"""Create unmodified Project Hub starters outside the source tree and beat them
through the game runner. No window is needed; this is a gameplay, not a GPU test.
Use the same pinned compiler and Jolt link setup as the Exported games workflow.
"""
import argparse
import json
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import tomllib

from check_game_export import make as export_and_inspect
from check_project_versions import check_selected_engine

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = {"platformer": ("my_hop", "hop"), "top-down": ("my_seed", "seed"),
            "third-person": ("my_room", "room"), "empty": ("my_empty", None)}
STARTERS = tuple(PROJECTS)


def run(argv, cwd, ok=True, timeout=900):
    child = subprocess.run(list(map(str, argv)), cwd=cwd, capture_output=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
    if (child.returncode == 0) != ok:
        raise RuntimeError(f"{argv!r}: exit {child.returncode}\n{child.stdout[-2500:]}\n{child.stderr[-3500:]}")
    return child.stdout


def tutorial_variant(project, kind):
    """Make the exact edit described in the published 2D and 3D tutorials.
    Only operates on the disposable project created by this smoke test."""
    copy = project.with_name(project.name + "_slow")
    shutil.copytree(project, copy, ignore=shutil.ignore_patterns("target", ".sprout"))
    file, old, new = {
        "platformer": ("hop.ct", "input.value.stick().x * hopper.speed", "input.value.stick().x * hopper.speed * 0.5"),
        "third-person": ("room.ct", "push.scaled(walker.speed)", "push.scaled(walker.speed * 0.5)"),
    }[kind]
    source = copy / "src" / file
    text = source.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"the documented edit no longer matches {source.name}"
    source.write_text(text.replace(old, new), encoding="utf-8")
    return copy


def play(sprout, carrot, parent, kinds, exports=None, edits=False):
    route = parent / ("play-physics.exe" if os.name == "nt" else "play-physics")
    check_selected_engine(sprout, parent)
    if set(kinds) & {"platformer", "third-person"}:
        run([carrot, "build", "packages/script_host", "--example", "play_physics",
             "--locked", "--offline", "-o", route], ROOT)
    for kind in kinds:
        # Deliberately not named after a sample, inside the engine, or the cwd
        # of Studio. Source and engine paths may contain spaces.
        name, archive = PROJECTS[kind]
        print(f"Creating {name} via the {kind} starter", flush=True)
        target = parent / name
        command = [sprout, "game", "new", name, "--starter", kind, "--engine", ROOT, "--json"]
        made = json.loads(run(command, parent))
        assert made["ready"] and made["project"] == name, made
        assert (parent / made["scene"]).is_file()
        engine_version = tomllib.loads((ROOT / "packages/game/carrot.toml").read_text(encoding="utf-8"))["package"]["version"]
        meta = json.loads((target / "sprout.project.json").read_text(encoding="utf-8"))
        assert (meta["name"], meta["version"], meta["template"]) == (name, engine_version, kind), meta
        assert (target / "Sprout-LICENSE.txt").read_bytes() == (ROOT / "LICENSE").read_bytes()
        assert "license =" not in (target / "carrot.toml").read_text(encoding="utf-8")
        if kind == "top-down":
            assert (target / "sound/LICENSE.txt").read_bytes() == (ROOT / "games/script-demo/sound/LICENSE.txt").read_bytes()
        settings = json.loads((target / "game.sprout.json").read_text(encoding="utf-8"))
        assert settings["title"] == name
        assert settings["view"] == ("3d" if kind == "third-person" else "2d")
        # No hard-coded sample path or overwritten user files.
        before = {p.relative_to(target): p.read_bytes() for p in target.rglob("*") if p.is_file()}
        run(command, parent, ok=False)
        assert before == {p.relative_to(target): p.read_bytes() for p in target.rglob("*") if p.is_file()}
        if kind in {"platformer", "third-person"}:
            variant = [tutorial_variant(target, kind)] if edits else []
            body = run([route, target, *variant], parent, timeout=1500)
            if variant:
                print(next(line for line in body.splitlines() if "live tutorial edit kept every body in place" in line), flush=True)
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
        if exports and archive:
            exports.mkdir(parents=True, exist_ok=True)
            export_and_inspect(sprout, target, exports / (archive + ".zip"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sprout", type=Path, help="built Sprout CLI executable")
    parser.add_argument("--carrot", default=os.environ.get("CARROT_BIN", "carrot"))
    parser.add_argument("--only", choices=STARTERS, action="append", help="test one starter (repeatable)")
    parser.add_argument("--exports", type=Path, help="also export and inspect all three playable games here")
    parser.add_argument("--tutorial-edits", action="store_true", help="swap to the actual documented code edit and measure movement")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="sprout starter games ") as clean:
        play(args.sprout.resolve(strict=True), args.carrot, Path(clean).resolve(), args.only or STARTERS,
             args.exports.resolve() if args.exports else None, args.tutorial_edits)
