#!/usr/bin/env python3
"""Export the actual authored scene, verify its archive and run the real guest.

The Node oracle and optional Chromium exercise different parts of the SAME
freshly exported package. The browser test uses the game's original index.html
and real isolated-origin localStorage, not a second hand-written game.
"""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "games/screens-demo"


def export(sprout, project, name, success=True):
    p = subprocess.run([sprout, "export", "web", "--project-root", str(project), "--output", name, "--json"],
                       capture_output=True, timeout=900)
    try:
        value = json.loads(p.stdout)
    except ValueError:
        raise AssertionError((p.returncode, p.stdout, p.stderr[-3000:])) from None
    assert (p.returncode == 0) == success, (value, p.stderr[-3000:])
    return value


def world_game(sprout, args, tmp, name):
    game = ROOT / "games/world-web-demo"
    subprocess.run(["node", "--test", str(game / "web/world-model.test.mjs")], check=True, timeout=60)
    package = game / name
    # A large ordinary authored file proves the world profile also crosses the
    # bounded multipart startup path, not only the original tiny packet.
    tag = uuid.uuid4().hex[:12]
    extra = game / "data" / f"world-scene-{tag}.bin"
    payload = bytes(range(256)) * 2048
    with extra.open("xb") as stream:
        stream.write(payload)
    site = tmp / "world"
    site.mkdir()
    try:
        receipt = export(sprout, game, name)
        raw = package.read_bytes()
        assert len(raw) == receipt["bytes"] and hashlib.sha256(raw).hexdigest() == receipt["sha256"]
        with zipfile.ZipFile(package) as archive:
            names = archive.namelist()
            assert len(names) == len(set(names)) == receipt["files"]
            manifest = json.loads(archive.read("sprout-export.json"))
            assert manifest["version"] == 1 and manifest["profile"] == "release"
            assert manifest["entry"] == "index.html" and manifest["target"] == "wasm32-browser"
            assert set(names) == {row["path"] for row in manifest["files"]} | {"sprout-export.json"}
            required = {"index.html", "sprout.wasm", "sprout.mjs", "sprout-screen-scene.mjs", "sprout-save-slots.mjs",
                        "sprout-interop.mjs", "sprout-bulk.mjs", "sprout-world2d.mjs", "sprout-scene.json",
                        "licenses/Sprout-MIT.txt"}
            assert required <= set(names), names
            assert all(not Path(n).is_absolute() and ".." not in Path(n).parts and "\\" not in n for n in names)
            assert archive.testzip() is None
            for row in manifest["files"]:
                body = archive.read(row["path"])
                assert len(body) == row["bytes"] and hashlib.sha256(body).hexdigest() == row["sha256"]
            startup_bytes = archive.read("sprout-scene.json")
            assert 1024 * 1024 < len(startup_bytes) <= 8 * 1024 * 1024, len(startup_bytes)
            startup = json.loads(startup_bytes)
            assert startup["version"] == 1 and startup["world_2d"] is True
            assert startup["start"]["setup"]["root"] == "", "native project root in browser bundle"
            objects = startup["start"]["scene"]
            assert len(objects) == 7 and any(row["mesh"] == "sphere" for row in objects)
            assert len(startup["textures"]) == 1
            texture = startup["textures"][0]
            assert (texture["file"], texture["width"], texture["height"]) == ("art/gardener.png", 8, 8)
            assert len(texture["rgba"]) == 256 and texture["rgba"][:4] == [0,0,0,0] and texture["rgba"][4:8] == [128,199,166,255]
            files = {item["file"]: bytes(item["bytes"]) for item in startup["files"]}
            assert files["data/garden.data.json"] == (game / "data/garden.data.json").read_bytes()
            assert files["data/garden.txt"] == (game / "data/garden.txt").read_bytes()
            assert files[f"data/{extra.name}"] == payload, "ordinary binary data changed during export"
            screens = {item["name"]: json.loads(item["text"]) for item in startup["start"]["setup"]["screens"]}
            assert screens["garden"] == json.loads((game / "screens/garden.screen.json").read_text(encoding="utf-8"))
            data = {item["file"]: item["text"] for item in startup["start"]["setup"]["data"]}
            assert data["data/garden.data.json"] == (game / "data/garden.data.json").read_bytes().decode("utf-8")
            archive.extractall(site)
        print(f"Garden archive {len(raw)} bytes; Wasm {(site/'sprout.wasm').stat().st_size} bytes; "
              f"startup {(site/'sprout-scene.json').stat().st_size} bytes", flush=True)
        shutil.copyfile(game / "web/verify.mjs", site / "verify-node.mjs")
        subprocess.run(["node", str(site / "verify-node.mjs")], check=True, timeout=90)
        if args.chromium:
            browser_check = runpy.run_path(str(ROOT / "spikes/platforms/web/check.py"))["browser_check"]
            browser_work = tmp / "world-browser"
            browser_work.mkdir()
            browser_check(site, args.chromium, args.isolated_container, browser_work,
                          verifier=game / "web/browser-verify.mjs", need_gpu=False)
        assert not list(game.glob(".sprout-export-*")) and not list(game.glob(".sprout-staging-*"))
    finally:
        package.unlink(missing_ok=True)
        extra.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sprout", type=Path)
    parser.add_argument("--chromium")
    parser.add_argument("--isolated-container", action="store_true", help="disposable local browser test only")
    a = parser.parse_args()
    sprout = str(a.sprout.resolve(strict=True))
    tag = uuid.uuid4().hex[:12]
    name = f"browser-scene-probe-{tag}.zip"
    package = GAME / name
    # The startup JSON must cross more than one 1 MiB host RPC. Use actual
    # ordinary authored binary data, whose exact byte order is later checked.
    extra = GAME / "data" / f"browser-scene-{tag}.bin"
    payload = bytes(range(256)) * 2048
    with extra.open("xb") as stream:
        stream.write(payload)
    with tempfile.TemporaryDirectory(prefix="sprout-browser-scene-") as temp:
        tmp = Path(temp)
        site = tmp / "site"
        site.mkdir()
        try:
            # Refuse native-only game physics explicitly. The lack of a world
            # browser provider cannot be hidden behind a blank playable page.
            for game in (ROOT / "games/hop-demo", ROOT / "games/room-demo"):
                failure = export(sprout, game, name, False)
                assert failure["code"] == "web_scene_runtime", failure
                assert "physics" in failure["suggestion"].lower(), failure
                assert not (game / name).exists()
            receipt = export(sprout, GAME, name)
            raw = package.read_bytes()
            assert len(raw) == receipt["bytes"] and hashlib.sha256(raw).hexdigest() == receipt["sha256"]
            with zipfile.ZipFile(package) as archive:
                names = archive.namelist()
                assert len(names) == len(set(names)) == receipt["files"]
                manifest = json.loads(archive.read("sprout-export.json"))
                assert manifest["entry"] == "index.html" and manifest["target"] == "wasm32-browser"
                assert set(names) == {row["path"] for row in manifest["files"]} | {"sprout-export.json"}
                required = {"index.html", "sprout.wasm", "sprout.mjs", "sprout-screen-scene.mjs", "sprout-save-slots.mjs",
                            "sprout-interop.mjs", "sprout-bulk.mjs", "sprout-world2d.mjs", "sprout-scene.json", "licenses/Sprout-MIT.txt"}
                assert required <= set(names), names
                assert all(not Path(n).is_absolute() and ".." not in Path(n).parts and "\\" not in n for n in names)
                assert archive.testzip() is None
                for row in manifest["files"]:
                    body = archive.read(row["path"])
                    assert len(body) == row["bytes"] and hashlib.sha256(body).hexdigest() == row["sha256"]
                startup_bytes = archive.read("sprout-scene.json")
                assert 1024 * 1024 < len(startup_bytes) <= 8 * 1024 * 1024, len(startup_bytes)
                startup = json.loads(startup_bytes)
                file = next(item for item in startup["files"] if item["file"] == f"data/{extra.name}")
                assert bytes(file["bytes"]) == payload, "ordinary binary data changed during export"
                assert startup["start"]["setup"]["root"] == "", "native project root in browser bundle"
                assert len(startup["start"]["scene"]) == 8
                archive.extractall(site)
            print(f"Scene archive {len(raw)} bytes; Wasm {(site/'sprout.wasm').stat().st_size} bytes; "
                  f"startup {(site/'sprout-scene.json').stat().st_size} bytes", flush=True)
            # The verification code isn't a game asset. The archived HTML,
            # glue, host modules and guest are consumed without modification.
            shutil.copyfile(GAME / "web/verify.mjs", site / "verify-node.mjs")
            subprocess.run(["node", str(site / "verify-node.mjs")], check=True, timeout=90)
            if a.chromium:
                browser_check = runpy.run_path(str(ROOT / "spikes/platforms/web/check.py"))["browser_check"]
                browser_check(site, a.chromium, a.isolated_container, tmp,
                              verifier=GAME / "web/browser-verify.mjs", need_gpu=False)
            else:
                print("No real browser requested; DOM behavior not verified")
            assert not list(GAME.glob(".sprout-export-*")) and not list(GAME.glob(".sprout-staging-*"))
            world_game(sprout, a, tmp, name)
        finally:
            package.unlink(missing_ok=True)
            extra.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
