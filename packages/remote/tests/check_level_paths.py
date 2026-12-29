#!/usr/bin/env python3
"""Build a level without a mouse or a screen, as skills/sprout/SKILL.md says, and
get the very files that Studio's panes, pointer and keys make.

Usage: check_level_paths.py PATH_TO_SPROUT. The other half is the test in
editor/desktop/src/level_fixture_tests.ct; both compare with level_fixture/.
"""
import base64
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from check_live_game import ROOT, Remote  # noqa: E402

FIXTURE = ROOT / "editor/desktop/src/level_fixture"
ACTOR = dict(component="sprout.Actor", type_id="4a877cfd6c12cc6b")


def build_scene(call):
    def edit(method, **params):
        return call("scene.dispatch", method=method, params=params)

    garden = "0000000000000001"
    for id, name, parent, (x, y, z) in [
            (garden, "Garden", None, (0, 0, 0)),
            ("0000000000000002", "Sapling", garden, (-1.5, 1, 0)),
            ("0000000000000003", "Lantern", garden, (2, -0.5, 1)),
            ("0000000000000004", "TileMap", None, (0, 0, 0))]:
        edit("create_entity", id=id, name=name, parent=parent, position=dict(x=x, y=y, z=z))
        if name != "TileMap":
            edit("add_component", address=dict(id=id, **ACTOR),
                 value=dict(health=100, enabled=True, label=name, tags=[]))
    edit("rename_entity", id="0000000000000002", name="Hero")
    tiles = "0000000000000004"
    edit("set_position", id=tiles, position=dict(x=-6, y=3, z=0))
    edit("set_visual", id=tiles, visual=dict(
        mesh="marker", color="#ffffff", rotation=dict(x=0, y=0, z=0), scale=dict(x=1, y=1, z=1)))
    edit("set_node", id=tiles, node=dict(kind="TileMap", settings=[
        dict(name="texture", value="sheet.png"), dict(name="cell", value="0.5")]))


def build_level(call):
    def edit(method, **params):
        return call("level.dispatch", method=method, params=params)

    def line(tile, y, first, last):
        edit("brush", layer=1, tile=tile, radius=0, cells=[dict(x=x, y=y) for x in range(first, last + 1)])

    def tile(id, frame, low=16, one_way=False, solid=True):
        corners = [(0, 0), (16, 0), (16, low), (0, low)] if solid else []
        edit("define_tile", id=id, terrain=0, frames=[frame], frame_ticks=1, variations=[], rules=[],
             pivot=dict(x=0, y=0), collision=[dict(x=x, y=y) for x, y in corners], one_way=one_way)

    call("level.new", width=8, height=8, seed=1234, grid=dict(kind="Rect", width=16, height=16),
         atlas=dict(width=64, height=16, tile_w=16, tile_h=16, margin=0, gap=0))
    # The third part of the picture is empty.
    for id, frame in ((1, 0), (2, 1), (3, 3)):
        tile(id, frame, solid=False)
    line(1, 5, 0, 7)
    tile(1, 0)
    edit("flood", layer=1, at=dict(x=3, y=7), tile=2)
    tile(2, 1)
    line(3, 3, 2, 4)
    tile(3, 3, low=4, one_way=True)
    line(1, 0, 0, 7)
    edit("undo")
    line(0, 3, 4, 4)
    edit("undo")
    edit("redo")


def build_tools(call):
    """What the Tile, Layers and Map parts of the pane do, as commands. The other
    half is editor/desktop/src/level_desk_tests.ct."""
    def edit(method, **params):
        return call("level.dispatch", method=method, params=params)

    def at(x, y):
        return dict(x=x, y=y)

    call("level.new", width=8, height=8, seed=1234, grid=dict(kind="Diamond", width=16, height=8),
         atlas=dict(width=64, height=16, tile_w=16, tile_h=16, margin=0, gap=0))
    plain = dict(terrain=0, frame_ticks=1, variations=[], rules=[], pivot=at(0, 0), collision=[], one_way=False)
    for id, frame in ((1, 0), (2, 1), (3, 3)):
        edit("define_tile", **dict(plain, id=id, frames=[frame]))
    edit("put_layer", id=2, name="Hills", order=-1, visible=True, locked=True, opacity=229,
         parallax_x256=192, parallax_y256=256)
    edit("define_tile", **dict(plain, id=1, frames=[0, 1], frame_ticks=3, pivot=at(0, 1),
                               collision=[at(8, 2), at(16, 8), at(8, 12), at(0, 8)]))
    edit("define_tile", **dict(plain, id=2, frames=[1], terrain=1, variations=[3], rules=[dict(mask=1, frame=3)]))
    edit("brush", layer=1, tile=2, radius=0, cells=[at(1, 0)])
    layout = dict(
        guides_x=[24], guides_y=[], snap_grid=16,
        lights=[dict(id=1, center=at(24, 32), radius=80, rgba=0x8ecbffff, strength256=288)],
        occluders=[dict(id=1, origin=at(-16, 40), vertices=[at(0, 0), at(32, 0), at(32, 8), at(0, 8)])],
        preview=dict(width=2556, height=1179, scale256=768, left=177, top=0, right=177, bottom=63))
    edit("set_layout", **layout)
    # A layer that goes away and comes back has its cells again.
    edit("put_layer", id=3, name="Gone", order=1, visible=True, locked=False, opacity=255,
         parallax_x256=256, parallax_y256=256)
    edit("drop_layer", id=1)
    edit("undo")
    edit("drop_layer", id=3)


def link(at, to):
    """A link to a folder, which needs no right on Windows as a junction."""
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(at), str(to)], check=True, capture_output=True)
    else:
        at.symlink_to(to, target_is_directory=True)


def main():
    exe = str(Path(sys.argv[1]).resolve())
    with tempfile.TemporaryDirectory(prefix="sprout-level-") as folder:
        try:
            check(exe, Path(folder))
        finally:
            for left in Remote.running:
                if left.poll() is None:
                    left.kill()
                    left.wait(timeout=10)
    print("Level: the same bytes from the service as from Studio; writes are opt-in and stay in the project.")


def check(exe, home):
    game, outside = home / "game", home / "outside"
    game.mkdir()
    outside.mkdir()
    (outside / "key").write_text("secret")

    # Whoever starts the server decides whether files may change.
    shut = Remote(exe, game, allow=False)
    shut.refused("write_not_allowed", "asset.write", path="a.txt", text="x")
    shut.refused("write_not_allowed", "scene.save")
    assert shut("asset.list") == {"files": [], "cut": False}
    shut.close()
    assert not list(game.iterdir())

    call = Remote(exe, game, allow=False, more=["--allow-write", "--world", "7370726f75740001"])
    sheet = (FIXTURE / "sheet.png").read_bytes()
    put = call("asset.write", path="sheet.png", base64=base64.b64encode(sheet).decode())
    assert put["sha256"] == hashlib.sha256(sheet).hexdigest()
    build_scene(call)
    build_level(call)
    call("scene.save")
    first = call("level.save")
    for name in ("scene.sprout.json", "level.sprout.json", "sheet.png"):
        made, wanted = (game / name).read_bytes(), (FIXTURE / name).read_bytes()
        assert made == wanted, f"{name} is not what Studio saves:\n{made.decode(errors='replace')}"
    assert [f["path"] for f in call("asset.list")["files"]] == \
        ["level.sprout.json", "scene.sprout.json", "sheet.png"]
    assert base64.b64decode(call("asset.read", path="sheet.png")["base64"]) == sheet

    # The other tools of the pane, on a diamond level of its own project.
    other = home / "tools"
    other.mkdir()
    tools = Remote(exe, other, allow=False, more=["--allow-write"])
    build_tools(tools)
    tools("level.save")
    made, wanted = ((folder / name).read_bytes() for folder, name in
                    ((other, "level.sprout.json"), (FIXTURE, "tools.sprout.json")))
    assert made == wanted, f"tools.sprout.json is not what Studio saves:\n{made.decode(errors='replace')}"
    tools.close()

    # A file is replaced only by who knows what is in it.
    call("level.dispatch", method="undo", params={})
    call.refused("file_changed", "level.save")
    second = call("level.save", replaces=first["sha256"])
    call.refused("file_changed", "level.save", replaces=first["sha256"])
    (game / "level.sprout.json").write_text("edited outside")
    call.refused("file_changed", "level.save", replaces=second["sha256"])
    assert (game / "level.sprout.json").read_text() == "edited outside"

    # Nothing outside the project is read or written, not even through a link.
    link(game / "door", outside)
    for path, code in (("../outside/new", "path_traversal"), (str(outside / "new"), "absolute_path"),
                       ("door/new", "linked_path"), (".git/hooks/pre-commit", "hidden_path"),
                       ("target/new", "hidden_path"), ("nul", "invalid_path")):
        call.refused(code, "asset.write", path=path, text="x")
    call.refused("linked_path", "asset.read", path="door/key")
    call.refused("linked_path", "asset.list", folder="door")
    assert not any(f["path"].startswith("door") for f in call("asset.list")["files"])
    call.refused("invalid_param_range", "asset.write", path="a", text="x", base64="eA==")
    call.refused("game_not_allowed", "game.start")
    call.close()
    assert sorted(p.name for p in outside.iterdir()) == ["key"] and not (game / ".git").exists()
    assert not [p for p in game.iterdir() if p.name.startswith(".")], "a temporary file was left"


if __name__ == "__main__":
    main()
