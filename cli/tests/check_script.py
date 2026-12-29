"""Edit a game package while the real CLI is running its scene.

Usage: check_script.py PATH_TO_SPROUT [--cycles N]. Needs the pinned carrot on PATH.
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "spikes/reload"))
from measure import assert_live_image, usage  # noqa: E402

DEMO = ROOT / "games/script-demo"
EXT = {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so")
# Memory that 1,000 swaps may add after the first tenth has warmed the caches.
GROWTH_KIB = 1024


def run(binary, *args, cwd, code=0, data=None):
    done = subprocess.run([str(binary), *args], cwd=cwd, input=data, capture_output=True,
                          text=True, encoding="utf-8", timeout=120)
    if done.returncode != code:
        raise AssertionError((args, done.returncode, done.stdout, done.stderr))
    return done.stdout


class Watcher:
    """The CLI playing a scene in real time, read line by line."""

    def __init__(self, binary, cwd, *args, errors=None):
        self.p = subprocess.Popen([str(binary), "game", "run", *args, "--watch", "--json"], cwd=cwd,
                                  stdout=subprocess.PIPE, stderr=errors, text=True, encoding="utf-8")
        self.lines = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            self.lines.put(json.loads(line))
        self.lines.put(None)

    def until(self, wanted, seconds=60):
        """Return the first event that satisfies `wanted`, with all before it."""
        seen = []
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                event = self.lines.get(timeout=max(0.01, end - time.monotonic()))
            except queue.Empty:
                break
            seen.append(event)
            if event is None:
                break
            if wanted(event):
                return event, seen
        raise AssertionError(f"expected event did not arrive; saw {seen[-10:]}")

    def close(self):
        self.p.kill()
        self.p.wait(timeout=10)


def logged(text):
    return lambda e: e is not None and text in e.get("log", {}).get("text", "")


def reload(state):
    return lambda e: e is not None and e.get("reload") == state


def only_live_generation(game, watcher):
    """Every published swap must retire the previous image and its own files."""
    staging = game / "target/sprout-live"
    builds = sorted(staging.iterdir())
    assert len(builds) == 1, f"replaced builds were not removed: {builds}"
    library = builds[0] / ("game" + EXT)
    assert library.is_file() and library.stat().st_size, f"missing live library: {library}"
    assert_live_image(watcher.p.pid, staging, library)
    return builds[0]


def check_new_and_live(binary, cwd):
    created = json.loads(run(binary, "game", "new", "my_game", "--engine", str(ROOT), "--json", cwd=cwd))
    assert created["ready"], created
    game = cwd / "my_game"
    glue = (DEMO / "src/lib.ct").read_text()
    run(binary, "game", "glue", str(DEMO), cwd=cwd)
    assert (DEMO / "src/lib.ct").read_text() == glue, "the demo's generated library glue is out of date"
    run(binary, "game", "new", "my_game", "--engine", str(ROOT), cwd=cwd, code=1)
    run(binary, "game", "new", "../outside", "--engine", str(ROOT), cwd=cwd, code=1)
    subprocess.run(["carrot", "test", str(game)], check=True, capture_output=True, timeout=120)
    subprocess.run(["carrot", "fmt", "--check", str(game)], check=True, capture_output=True, timeout=60)

    source = game / "src/game.ct"
    original = source.read_text()
    counting = original.replace("component, system}", "component, system, Log}").replace(
        "    speed: f32,\n}", "    speed: f32,\n    count: u32,\n}").replace(
        "Mover { speed: 3.0 }", "Mover { speed: 3.0, count: 0 }").replace(
        "&Mover)>", "&mut Mover)>").replace("time: Res<Time>)", "time: Res<Time>, log: Log)").replace(
        "        at.position =", "        mover.count += 1\n        if mover.count % 30 == 0 {\n"
        "            log.info(format(\"one {} at {}\", mover.count, mover.speed).as_str())\n        }\n"
        "        at.position =")
    assert counting != original
    source.write_text(counting)
    live = Watcher(binary, cwd, "my_game")
    try:
        live.until(logged("one 60 at 3"))
        first = only_live_generation(game, live)
        # A broken edit is reported and the running game does not notice.
        source.write_text(counting.replace("mover.count += 1", "mover.count += nonsense"))
        refused, _ = live.until(reload("refused"))
        assert "nonsense" in refused["detail"], refused
        at = 1 + counting[:counting.index("mover.count += 1")].count("\n")
        assert refused["detail"].startswith(f"The build stopped at src/game.ct:{at}:"), refused
        before, _ = live.until(logged("one "))
        assert only_live_generation(game, live) == first, "refused edit disturbed the live generation"
        # A good edit keeps the count, takes the new default speed and new text.
        source.write_text(counting.replace("speed: 3.0", "speed: 7.0").replace('"one {}', '"two {}'))
        swapped, _ = live.until(reload("swapped"))
        after, _ = live.until(logged("two "))
        second = only_live_generation(game, live)
        assert second != first and not first.exists(), "the original generation is still present"
        count = lambda e: int(re.search(r" (\d+) at", e["log"]["text"])[1])
        assert count(after) > count(before) and after["log"]["text"].endswith("at 7"), (before, after)
        assert after["log"]["frame"] == count(after), "a frame was lost or repeated across the swap"
        # A same-size edit with the precise timestamps restored used to be
        # invisible to a running game. Exercise the real two-image reload.
        original_stat = source.stat()
        previous = source.read_bytes()
        updated = previous.replace(b'"two {}', b'"six {}')
        assert previous != updated and len(previous) == len(updated)
        source.write_bytes(updated)
        os.utime(source, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
        live.until(reload("swapped"))
        with_same_time, _ = live.until(logged("six "))
        assert count(with_same_time) > count(after) and with_same_time["log"]["frame"] == count(with_same_time)
        third = only_live_generation(game, live)
        assert third not in (first, second) and not second.exists(), "the second generation was not retired"
        print(f"edit reached the running game in {swapped['detail']}")
    finally:
        live.close()


def check_demo(binary):
    lines = [json.loads(x) for x in run(binary, "game", "run", str(DEMO), "--stick", "1,0", "--frames", "120",
                                        "--json", cwd=ROOT).splitlines()]
    end = lines[-1]
    values = {v["name"]: v["value"] for v in end["end"]["values"]}
    # Keep the original walkthrough invariant, plus explicitly check the newly
    # authored settings. Other resources/locals may legitimately be present.
    assert values.get("Score.seeds") == 2, end
    assert values.get("Preferences.volume_percent") == 70, end
    assert any("escaped after" in e.get("log", {}).get("text", "") for e in lines), lines
    known = json.loads(run(binary, "game", "list", str(DEMO), "--json", cwd=ROOT))
    parts = {k["name"] for k in known["components"]}
    assert {"Transform", "Player", "Seed", "Beetle", "Gate", "Sprinkler", "Fading"} <= parts, known
    order = [k["name"] for k in known["systems"]]
    assert order.index("walk") < order.index("collect") < order.index("open_gate"), order


def check_failures(binary, cwd):
    scene = json.loads((DEMO / "scene.sprout.json").read_text())
    scene["game_components"][3]["part"]["settings"] = [{"name": "range", "value": "far"}]
    scene["game_components"][4]["part"]["name"] = "Gaet"
    bad = cwd / "bad.json"
    bad.write_text(json.dumps(scene))
    out = run(binary, "game", "run", str(DEMO), "--scene", str(bad), "--frames", "3", cwd=cwd)
    assert 'Beetle: Beetle range cannot be "far"' in out, out
    assert "Gate: there is no component Gaet; this game has: Beetle" in out, out
    run(binary, "game", "run", str(DEMO), "--stick", "2,0", cwd=cwd, code=2)
    run(binary, "game", "list", str(ROOT / "packages/core"), cwd=cwd, code=1)
    # Mistakes in the annotations are found before the compiler runs.
    broken = cwd / "broken"
    (broken / "src").mkdir(parents=True)
    (broken / "carrot.toml").write_text('[package]\nname = "broken"\n[lib]\nkind = "shared"\n')
    (broken / "src/a.ct").write_text("#[component]\nstruct A {}\n#[resource]\nstruct A {}\n")
    done = subprocess.run([str(binary), "game", "glue", str(broken)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 1 and "src/a.ct:4: A is also defined in a.ct:2" in done.stdout + done.stderr, done

PROBE = """//! Says how the platformer goes, for the test that edits it.
priv use hop.{Hopper, Score}
priv use sprout_game.{CharacterController, Input, Log, Query, Res, Transform, With, after, system}

#[system, after("steer")]
fn probe(hoppers: Query<(&Transform, &CharacterController), With<Hopper>>, score: Res<Score>, input: Res<Input>, log: Log) {
    for (at, body) in hoppers.iter() {
        if input.value.pressed("jump") {
            log.info("jump pressed")
        }
        log.info(format("at {:.4} wish {:.2} coins {} stick {:.2} held {}", at.position.x, body.wish.x,
            score.value.coins, input.value.stick().x, input.value.held("jump")).as_str())
    }
}
"""
# A component and two systems that the running game has never heard of.
ECHO = """//! Added to the game while it runs.
priv use sprout_game.{Commands, Log, Query, component, system}

#[component]
struct Echo {
    steps: u32,
}
Echo : Default {
    fn default(): Echo {
        Echo { steps: 0 }
    }
}

#[system]
fn call(echoes: Query<&Echo>, commands: Commands) {
    if echoes.iter().next().is_none() {
        commands.spawn_with("Echo", Echo.default())
    }
}

#[system]
fn answer(echoes: Query<&mut Echo>, log: Log) {
    for echo in echoes.iter() {
        echo.steps += 1
        log.info(format("echo {}", echo.steps).as_str())
    }
}
"""


def check_platformer(binary, cwd):
    """Edit Cliff hop while it is played with a held stick and a held jump."""
    game, engine = cwd / "hop", cwd / "engine"
    shutil.copytree(ROOT / "games/hop-demo", game, ignore=shutil.ignore_patterns("target", "*.lock"))
    manifest = game / "carrot.toml"
    text = manifest.read_text(encoding="utf-8").replace("../../packages", (ROOT / "packages").as_posix())
    manifest.write_text(text, encoding="utf-8")
    # Close to a coin, so the score is not the one the game starts with.
    level = game / "scene.sprout.json"
    scene = json.loads(level.read_text(encoding="utf-8"))
    hopper = next(e for e in scene["entities"] if e["name"] == "Hopper")
    hopper["position"]["x"] = 1.4
    level.write_text(json.dumps(scene), encoding="utf-8")
    source = game / "src/hop.ct"
    original = source.read_text(encoding="utf-8")
    (game / "src/probe.ct").write_text(PROBE, encoding="utf-8")
    places, presses = [], []

    def follow(events):
        """Every frame said one line, and none moved the hopper more than a step."""
        for e in events:
            said = (e or {}).get("log", {}).get("text", "")
            if said.startswith("at "):
                word = said.split()
                assert word[7:] == ["0.02", "held", "true"] and word[6] == "stick", said
                places.append((e["log"]["frame"], float(word[1]), float(word[3]), int(word[5])))
            elif said == "jump pressed":
                presses.append(e["log"]["frame"])
    errors = open(cwd / "errors.txt", "w+", encoding="utf-8", errors="replace")
    live = Watcher(binary, cwd, "hop", "--stick", "0.02,0", "--hold", "jump", errors=errors)
    times = []

    def wait(wanted):
        event, seen = live.until(wanted, 150)
        follow(seen)
        return event

    try:
        wait(lambda e: logged("at ")(e) and e["log"]["frame"] >= 60)
        # A new component with its systems joins at a frame boundary.
        (game / "src/echo.ct").write_text(ECHO, encoding="utf-8")
        times.append(wait(reload("swapped"))["detail"])
        wait(logged("echo 30"))
        # A syntax error, and code for another engine, leave the old game playing.
        source.write_text(original.replace("body.wish = Vec3.new(", "body.wish = = Vec3.new("), encoding="utf-8")
        refused = wait(reload("refused"))["detail"]
        assert refused.startswith("The build stopped at src/hop.ct:"), refused
        wait(logged("echo "))
        source.write_text(original, encoding="utf-8")
        times.append(wait(reload("swapped"))["detail"])
        shutil.copytree(ROOT / "packages", engine, ignore=shutil.ignore_patterns("target", "*.lock", "script_host"))
        guest = engine / "game/src/guest.ct"
        code = guest.read_text(encoding="utf-8")
        newer = re.sub(r"(const STAGE_ABI: u32 = )(\d+)", lambda m: m[1] + str(int(m[2]) + 1), code)
        assert newer != code
        guest.write_text(newer, encoding="utf-8")
        manifest.write_text(text.replace((ROOT / "packages").as_posix(), engine.as_posix()), encoding="utf-8")
        refused = wait(reload("refused"))["detail"]
        assert "built for another version of sprout_game" in refused, refused
        echo = int(wait(logged("echo "))["log"]["text"].split()[1])
        # The engine it was made for is back, with an edit of a system.
        source.write_text(original.replace("stick().x * hopper.speed", "stick().x * hopper.speed * 2.0"),
                          encoding="utf-8")
        manifest.write_text(text, encoding="utf-8")
        times.append(wait(reload("swapped"))["detail"])
        assert int(wait(logged("echo "))["log"]["text"].split()[1]) > echo, "the new component lost its value"
        edited = places[-1][0]
        wait(lambda e: logged("at ")(e) and e["log"]["frame"] >= edited + 30)
        # Builds made while playing have no debug information; a panic still names its line.
        source.write_text(original.replace("        body.wish =", '        panic("lost the way")\n        body.wish ='),
                          encoding="utf-8")
        assert live.p.wait(timeout=150) != 0
        errors.seek(0)
        said = errors.read().replace("\\", "/")
        line = 1 + original[:original.index("        body.wish =")].count("\n")
        assert f"src/hop.ct:{line}:" in said and "lost the way" in said, said
    finally:
        live.close()
        errors.close()
    assert presses == [places[0][0]], f"a held jump was pressed again: {presses}"
    for a, b in zip(places, places[1:]):
        assert b[0] == a[0] + 1, f"a frame was lost or repeated: {a}, {b}"
        assert abs(b[1] - a[1]) < 0.03 and b[3] >= a[3], f"the hopper lost its place: {a}, {b}"
    assert places[0][2] == 0.1 and places[-1][2] == 0.2, f"the edited system does not run: {places[-1]}"
    assert places[-1][3] == 1, f"no coin was carried over the edits: {places[-1]}"
    slow = [t for t in times if int(t.split()[0]) > 3000]
    print(f"edits reached the running platformer in {', '.join(times)}"
          + (f"; {len(slow)} over the 3 s limit" if slow else ""))


def told(*command, lines=60):
    """What a tool of macOS says, shortened; it must not hide the first failure."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=120)
        text = (done.stdout + done.stderr).splitlines()
    except (OSError, subprocess.TimeoutExpired) as why:
        text = [repr(why)]
    print(f"\n--- {' '.join(command)}", *(line[:240] for line in text[:lines]), sep="\n", flush=True)


def explain_growth(command, cycles, images, pair, env):
    """Name what grew on macOS: regions, kinds of blocks, and who made the lost ones."""
    def look(pid, tenth):
        if tenth in (1, 10):
            told("vmmap", "-summary", str(pid))
            told("heap", "-s", str(pid))
        if tenth == 10:
            told("leaks", "--groupByType", str(pid), lines=160)
            told("malloc_history", str(pid), "-allBySize", lines=120)

    # Each stack is recorded, which takes long, so there are fewer swaps.
    env = dict(env, MallocStackLogging="1")
    tenths([*command, str(cycles)], cycles, images, pair, env, look)


def tenths(command, cycles, images, pair, env=None, look=None):
    """Run a program that swaps two images, and measure it after every tenth."""
    first, second = pair
    p = subprocess.Popen(command, stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True, env=env)
    sizes = []
    received = queue.Queue()
    def read_reports():
        for line in p.stdout:
            received.put(line)
        received.put(None)
    threading.Thread(target=read_reports, daemon=True).start()
    try:
        for i in range(1, 11):
            line = received.get(timeout=180)
            assert line is not None, f"the host stopped after {len(sizes)} tenths, status {p.wait(10)}"
            assert int(line.strip()) == cycles * i // 10, line
            sizes.append(usage(p.pid))
            expected = first if int(line.strip()) % 2 == 0 else second
            assert_live_image(p.pid, images, expected)
            if look:
                look(p.pid, i)
            p.stdin.write("\n")
            p.stdin.flush()
        assert p.wait(timeout=30) == 0
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(timeout=10)
    return sizes


def check_soak(cwd, cycles, release=False):
    if cycles < 10 or cycles % 10:
        raise ValueError("cycles must be a positive multiple of ten")
    images = cwd / "images"
    images.mkdir()
    soak, first, second = cwd / "soak.exe", images / f"a{EXT}", images / f"b{EXT}"
    builds = [["packages/script_host", "--example", "reload_soak", "-o", str(soak)],
              [str(DEMO), "-o", str(first)], [str(DEMO), "-o", str(second)]]
    # The walkthrough builds the same game meanwhile, and the compiler links all
    # builds of a library at one place in the target folder.
    env = dict(os.environ, CARROT_TARGET_DIR=str(cwd / "target"))
    for args in builds:
        subprocess.run(["carrot", "build", *args, "--locked", *(["--release"] if release else [])], cwd=ROOT, env=env, check=True, capture_output=True, timeout=300)
    def grown(program, what, env=None):
        sizes = tenths([str(program), str(first), str(second), str(cycles)], cycles, images, (first, second), env)
        key = "private_kib" if "private_kib" in sizes[0] else "rss_kib"
        series = [s[key] for s in sizes]
        print(f"{what}, {key} per tenth: {series}", flush=True)
        return series[-1] - series[0]

    growth = grown(soak, f"{cycles} swaps")
    if sys.platform == "darwin":
        # The loader keeps a little of every load, and so does the C library of the
        # exit hook in each library that Carrot builds. Only the rest is Sprout's.
        hooks = cwd / "hooks.dylib"
        subprocess.run(["cc", "-O1", "-Wall", "-Werror", "-dynamiclib", "-o", str(hooks),
                        str(ROOT / "cli/tests/reload_hooks.c")], check=True, timeout=120)
        env = dict(os.environ, DYLD_INSERT_LIBRARIES=str(hooks))
        growth = grown(soak, "without the exit hooks of the games", env)
        control = cwd / "control"
        subprocess.run(["cc", "-O1", "-Wall", "-Werror", "-o", str(control),
                        str(ROOT / "cli/tests/reload_control.c")], check=True, timeout=120)
        growth -= max(0, grown(control, "the system loader alone, without them too", env))
        if growth > GROWTH_KIB:
            explain_growth([str(soak), str(first), str(second)], min(cycles, 2000), images, (first, second), env)
    # First tenth warms the allocator. The allowed drift is fixed rather than
    # growing with cycle count, so a linear leak cannot pass a longer soak.
    assert growth <= GROWTH_KIB, f"memory grew by {growth} KiB after the warmup"


def check_debug_switch(cwd):
    """The code of a running game is built again when a debugger is to follow it."""
    host = cwd / "debug_switch.exe"
    # Not the target folder of the soak, which builds at the same time.
    env = dict(os.environ, CARROT_TARGET_DIR=str(cwd / "target"))
    subprocess.run(["carrot", "build", "packages/script_host", "--example", "debug_switch", "--locked", "-o", str(host)],
                   cwd=ROOT, env=env, check=True, capture_output=True, timeout=300)
    # Four builds of a game, which share the machine with the other checks.
    done = subprocess.run([str(host), str(ROOT / "packages/game")], cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", timeout=400)
    assert done.returncode == 0, (done.stdout, done.stderr)
    print(done.stdout.strip(), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path, nargs="?")
    parser.add_argument("--cycles", type=int, default=1000)
    parser.add_argument("--soak-only", action="store_true", help="run the long native game reload independently of the CLI walkthrough")
    parser.add_argument("--release", action="store_true", help="build the soak runner and both guest images optimized")
    args = parser.parse_args()
    if args.soak_only:
        with tempfile.TemporaryDirectory(prefix="sprout-soak-") as tmp:
            check_soak(Path(tmp), args.cycles, args.release)
        return
    if args.binary is None:
        parser.error("a CLI binary is required unless --soak-only is used")
    binary = args.binary.resolve()
    with tempfile.TemporaryDirectory(prefix="sprout-game-") as tmp:
        folders = [Path(tmp, name) for name in ("live", "bad", "soak", "hop", "debug")]
        for f in folders:
            f.mkdir()
        # Independent processes in directories of their own.
        with ThreadPoolExecutor(5) as pool:
            jobs = [pool.submit(check_new_and_live, binary, folders[0]),
                    pool.submit(lambda: (check_demo(binary), check_failures(binary, folders[1]))),
                    pool.submit(check_platformer, binary, folders[3]),
                    pool.submit(check_debug_switch, folders[4]),
                    pool.submit(check_soak, folders[2], args.cycles, args.release)]
            for job in jobs:
                job.result()
    print("Game code: scaffold, live edit, edited platformer, refused build, kept state, switch to a debug build, failures and reload soak passed.")


if __name__ == "__main__":
    main()
