#!/usr/bin/env python3
"""Play a project's real game through `sprout remote`: its code, in its own process.

Usage: check_live_game.py PATH_TO_SPROUT [--picture DIR]. Needs the pinned carrot
on PATH and a GPU device (a software one will do). DIR keeps the pictures.
"""
from __future__ import annotations

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import queue
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
TOKEN = secrets.token_hex(32)


def png_pixels(encoded):
    """The decoder of the preview image check."""
    source = (Path(__file__).parent / "check_preview_image.py").read_text(encoding="utf-8")
    space = {}
    exec(source[source.index("import base64"):source.index("EXE =")]
         + source[source.index("def png_pixels"):source.index("class Client")], space)
    return space["png_pixels"](encoded)


class Remote:
    running = []

    def __init__(self, exe, root, allow=True, mcp=False, more=()):
        env = dict(os.environ, SPROUT_REMOTE_TOKEN=TOKEN, SPROUT_REMOTE_CLIENT_TOKEN=TOKEN)
        cmd = [exe, "remote", "--enable", "--project-root", str(root)]
        cmd += ["--allow-game"] * allow + ["--mcp-stdio"] * mcp + list(more)
        self.mcp, self.seq, self.lines = mcp, 0, queue.Queue()
        self.p = subprocess.Popen(cmd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE)
        Remote.running.append(self.p)
        threading.Thread(target=self._read, daemon=True).start()
        if mcp:
            self.request("initialize", dict(protocolVersion="2024-11-05", capabilities={},
                                            clientInfo={"name": "game-check", "version": "1"}))
            self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _read(self):
        for line in self.p.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def send(self, value):
        self.p.stdin.write(json.dumps(value).encode() + b"\n")
        self.p.stdin.flush()

    def request(self, method, params):
        self.seq += 1
        self.send(dict(jsonrpc="2.0", id=self.seq, method=method, params=params))
        line = self.lines.get(timeout=310)
        assert line is not None, "the server ended before its response"
        assert TOKEN.encode() not in line
        got = json.loads(line)
        assert got["id"] == self.seq, got
        return got

    def raw(self, name, **params):
        if self.mcp:
            return self.request("tools/call", dict(name=name, arguments=params))
        return self.request(name, dict(params, auth_token=TOKEN))

    def __call__(self, name, **params):
        got = self.raw(name, **params)
        assert "result" in got, (name, got)
        return got["result"]

    def refused(self, code, name, **params):
        got = self.raw(name, **params)
        assert got.get("error", {}).get("data", {}).get("code") == code, (name, got)
        return got["error"]

    def until(self, text, after=0, seconds=120):
        """Wait for a line of the game, and return the number of the next one."""
        end, seen = time.monotonic() + seconds, []
        while time.monotonic() < end:
            got = self("game.logs", after=after, wait_ms=2000)
            for i, line in enumerate(got["lines"]):
                if text in line["text"]:
                    return got["first"] + i + 1
                assert "Kept the running code" not in line["text"], line["text"]
            seen += [line["text"] for line in got["lines"]]
            after = got["next"]
        raise AssertionError(f"the game never said {text!r}, only {seen[-20:]}; {self('game.status')}")

    def close(self):
        self.p.stdin.close()
        assert self.p.wait(timeout=20) == 0
        assert TOKEN.encode() not in self.p.stderr.read()


def values(state):
    return {v["name"]: v["value"] for v in state["values"]}


def world(call):
    """Everything of the game that `game.inspect` shows, without its frame times."""
    first = call("game.inspect")
    out = [first["resources"], first["states"], first["counts"], first["total"]]
    for row in first["objects"]:
        out.append((row["id"], row["name"], call("game.inspect", object=row["id"])["components"]))
    return out


def play_through(call):
    """Fern walks past both seeds to the gate."""
    seen = []
    for _ in range(4):
        state = call("game.step", frames=60, x=1.0)
        state.pop("next_log")
        seen.append((state, world(call)))
    return seen


def copy_game(name, home):
    game = home / name
    shutil.copytree(ROOT / "games" / name, game, ignore=shutil.ignore_patterns("target"))
    manifest = game / "carrot.toml"
    manifest.write_text(manifest.read_text().replace("../../packages/", (ROOT / "packages").as_posix() + "/"))
    return game


def check_buttons(exe, home, pictures):
    """The buttons on a game's screen are pressed by name, and drawn."""
    call = Remote(exe, copy_game("hud-demo", home))
    call("game.start", scene="scene.sprout.json", wait_ms=200000)
    menu = call("game.picture", width=640, height=360)
    call("game.step", frames=1, press=["start"])
    for _ in range(3):
        call("game.step", frames=2, press=["harvest"])
    garden = next(r for r in call("game.inspect")["resources"] if r["name"] == "Garden")
    fields = {f["name"]: f["value"] for f in garden["fields"]}
    assert (fields["mode"], fields["score"]) == ("1", "3"), fields
    playing = call("game.picture", width=640, height=360)
    assert png_pixels(menu["png_base64"]) != png_pixels(playing["png_base64"]), "the menu stayed on the screen"
    keep(pictures, "menu", menu)
    keep(pictures, "garden", playing)
    call.close()


def check_screens(exe, home, pictures):
    """A screen of a file and one that code makes: seen, pressed by name, and drawn."""
    call = Remote(exe, copy_game("screens-demo", home))
    call("game.start", scene="scene.sprout.json", wait_ms=200000)
    call("game.step", frames=2)

    def opened():
        return {s["name"]: {e["key"]: e for e in s["elements"]} for s in call("game.inspect")["screens"]}

    assert list(opened()) == ["welcome"], opened()
    welcome = call("game.picture", width=640, height=360)
    call("game.step", frames=2, press=["welcome/begin"])
    market = opened()["market"]
    assert market["coins"]["text"] == "20 coins" and market["Rake"]["enabled"], market
    call("game.step", frames=2, press=["market/Rake"])
    market = opened()["market"]
    assert market["coins"]["text"] == "11 coins" and not market["Rake"]["enabled"], market
    call("game.step", frames=2, press=["market/Rake", "market/hide", "nowhere/x"])
    call.until("the screen market: Rake is disabled")
    call.until("the screen nowhere: it is not open")
    assert "Rake" not in opened()["market"], "what is sold out is still there"
    stall = call("game.picture", width=640, height=360)
    assert png_pixels(welcome["png_base64"]) != png_pixels(stall["png_base64"]), "the screen was not drawn"
    keep(pictures, "welcome", welcome)
    keep(pictures, "market", stall)
    call.close()


def check_drawing(exe, home, pictures):
    """What systems made and drew stays when the code is swapped, and a shader can be edited."""
    game = copy_game("atlas-demo", home)
    source = game / "src/atlas.ct"
    call = Remote(exe, game)
    call("game.start", scene="scene.sprout.json", wait_ms=200000)
    call("game.step", frames=20)

    def lands(shot):
        """How many pixels have a colour that only the buffer of the map holds."""
        wide, tall, data = png_pixels(shot["png_base64"])
        cells = zip(*[iter(data)] * 4)
        return sum(1 for r, g, b, _ in cells if (r, g, b) in PALETTE)

    def shot():
        return call("game.picture", width=640, height=360)

    PALETTE = {(0xB5, 0x53, 0x3C), (0xD9, 0xA4, 0x41), (0x5F, 0x8F, 0x4E), (0x4F, 0x7C, 0xA8), (0x8A, 0x5A, 0x9E),
               (0xC9, 0xC2, 0xA5)}
    before = shot()
    assert lands(before) > 5000, lands(before)
    after = call("game.status")["next_log"]
    # The new code draws up nothing by itself: startup systems do not run again.
    source.write_text(source.read_text().replace("pace: 0.5", "pace: 0.25"))
    call.until("The new code is running", after)
    kept = shot()
    assert lands(kept) == lands(before), "the map was lost with the old code"
    call("game.step", frames=120)
    assert png_pixels(shot()["png_base64"]) != png_pixels(kept["png_base64"]), "the new code no longer reaches the map"
    keep(pictures, "atlas", kept)
    call.close()


def keep(folder, name, shot):
    if folder:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{name}.png").write_bytes(base64.b64decode(shot["png_base64"]))


def check(exe, home, pictures):
    game = copy_game("script-demo", home)
    shutil.copy(game / "scene.sprout.json", home / "outside.json")

    # Whoever starts the server decides whether game code may run.
    shut = Remote(exe, game, allow=False)
    for name in ("game.start", "game.status", "game.step"):
        shut.refused("game_not_allowed", name, **(dict(frames=1) if name == "game.step" else {}))
    shut.close()
    assert not (game / "target").exists(), "a refused start built the game"

    call = Remote(exe, game)
    call.refused("game_missing", "game.status")
    call.refused("path_traversal", "game.start", scene="../outside.json")
    call.refused("unknown_param", "game.step", frames=1, hold=["jump"])
    call.refused("scene_file", "game.start", scene="missing.json")
    began = time.monotonic()
    opened = call("game.start", scene="scene.sprout.json", wait_ms=200000)
    print(f"built and open after {time.monotonic() - began:.1f} s")
    assert opened["phase"] == "Paused" and opened["frame"] == 0 and opened["objects"] == 6, opened
    call.refused("game_running", "game.start")
    time.sleep(0.3)
    assert call("game.status")["frame"] == 0, "the game went on by itself"

    # The same orders give the same game, to the last component.
    first = play_through(call)
    assert values(first[-1][0]).get("Score.seeds") == 2, first[-1][0]
    call.until("the gate is open")
    call("game.restart")
    assert play_through(call) == first, "the same steps gave another game"

    # Look inside and change it.
    inside = call("game.inspect", component="Seed")
    assert inside["total"] == 0, "both seeds were collected"
    call("game.restart")
    inside = call("game.inspect", component="Seed")
    seed = inside["objects"][0]["id"]
    assert [o["id"] for o in inside["objects"]] == ["0000000000000002", "0000000000000003"], inside
    call("game.set", object=seed, component="Seed", field="reach", value="0.1")
    parts = {p["name"]: p for p in call("game.inspect", object=seed)["components"]}
    assert {f["name"]: f["value"] for f in parts["Seed"]["fields"]}["reach"].startswith("0.1"), parts["Seed"]
    call.refused("game_refused", "game.set", object=seed, component="Seed", field="nonsense", value="1")
    call.refused("game_refused", "game.system", system="nonsense", on=False)
    call.refused("invalid_id", "game.inspect", object="2")
    for bad in (dict(frames=0), dict(frames=241), dict(frames=1, x=2), dict(frames=1, held="run")):
        call.refused("invalid_param_range", "game.step", **bad)
    systems = {s["name"] for s in call("game.profiler")["systems"]}
    assert {"walk", "collect", "sprinkle"} <= systems, systems
    call("game.system", system="sprinkle", on=False)
    quiet = call("game.step", frames=120)
    assert quiet["objects"] == 6, "a switched off system still made drops"
    call("game.system", system="sprinkle", on=True)

    # Pictures show the game, not the scene it began with.
    call("game.restart")
    shots = [call("game.picture", width=320, height=180)]
    call("game.step", frames=60, x=1.0)
    shots += [call("game.picture", width=320, height=180) for _ in range(2)]
    looks = [png_pixels(s["png_base64"]) for s in shots]
    assert all(look[:2] == (320, 180) and len(set(zip(*[iter(look[2])] * 4))) > 4 for look in looks)
    assert looks[0] != looks[1], "the picture did not follow the game"
    assert looks[1] == looks[2], "the same frame gave two pictures"
    assert [s["frame"] for s in shots] == [0, 60, 60] and shots[0]["kind"] == "live_game"
    print("drawn by", shots[0]["adapter"], "(software)" if shots[0]["software"] else "")
    keep(pictures, "start", shots[0])
    keep(pictures, "walked", shots[1])
    call.refused("invalid_param_range", "game.picture", width=4000, height=10)

    # A changed file is built and swapped in; the edited scene stays apart.
    garden = game / "src/garden.ct"
    good = garden.read_text()

    def change(old, new):
        # An edit that no longer matches would leave a file that builds.
        assert old in good, f"{garden} no longer holds {old!r}"
        garden.write_text(good.replace(old, new, 1))

    before = [line["text"] for line in call("game.logs", after=0)["lines"]]
    assert not any("The code changed" in line for line in before), before
    after = call("game.status")["next_log"]
    change('"seed {} found"', '"kernel {} found"')
    after = call.until("The new code is running", after)
    call("game.restart")
    call("game.step", frames=120, x=1.0)
    after = call.until("kernel 1 found", after)
    change("score.write().seeds += 1", "score.write().seeds += nothing")
    call.until("Kept the running code", after)

    # What the code prints is a line, what it learns of its owner is nothing,
    # and its crash is told without taking the server along.
    after = call("game.status")["next_log"]
    change(
        "    for at in players.iter() {\n        for (seed",
        '    println("spying {:?}", env.get("SPROUT_REMOTE_TOKEN").is_some() '
        '|| env.get("SPROUT_REMOTE_CLIENT_TOKEN").is_some())\n'
        '    if score.read().seeds == 1 {\n        panic("the garden is flooded")\n    }\n'
        "    for at in players.iter() {\n        for (seed")
    after = call.until("The new code is running", after)
    call("game.restart")
    call("game.step", frames=1)
    after = call.until("spying false", after)
    ended = call.refused("game_ended", "game.step", frames=240, x=1.0)
    assert "the garden is flooded" in ended["message"], ended
    call("game.logs")
    assert json.loads(call("scene.snapshot")["snapshot"])["world"] == "0000000000000001"

    # And the repaired game starts again.
    garden.write_text(good)
    call("game.start", scene="scene.sprout.json", wait_ms=200000)
    call("game.step", frames=1)
    call("game.stop")
    call.refused("game_missing", "game.status")
    call.close()

    # The same over MCP, with the edited scene, and no process left behind.
    builds = game / "target/sprout-live"
    crashed = set(builds.iterdir())  # swept a day later
    tool = Remote(exe, game, mcp=True)
    plain = lambda got: json.loads(got["content"][0]["text"])
    tool("scene.load", snapshot=(game / "scene.sprout.json").read_text(encoding="utf-8"))
    assert plain(tool("game.start", wait_ms=200000))["objects"] == 6
    plain(tool("game.step", frames=60, x=1.0))
    shown = tool("game.picture", width=320, height=180)["content"]
    assert shown[0]["mimeType"] == "image/png" and shown[1]["text"].startswith("Live game, frame 60"), shown[1]
    assert png_pixels(shown[0]["data"]) == looks[1], "MCP showed another picture"
    assert tool("game.step", frames=0)["isError"]
    tool.close()
    left = set(builds.iterdir()) - crashed
    assert not left, f"the game was left behind: {left}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("binary")
    parser.add_argument("--picture", type=Path)
    given = parser.parse_args()
    exe = str(Path(given.binary).resolve())
    with tempfile.TemporaryDirectory(prefix="sprout-live-game-", ignore_cleanup_errors=True) as folder:
        try:
            with ThreadPoolExecutor(2) as both:
                for part in [both.submit(f, exe, Path(folder), given.picture) for f in (check, check_buttons, check_screens, check_drawing)]:
                    part.result()
        finally:
            for left in Remote.running:
                if left.poll() is None:
                    left.kill()
                    left.wait(timeout=10)
    print("Live game: opt-in, deterministic, inspected, drawn, hot-reloaded and crashed without harm.")


if __name__ == "__main__":
    main()
