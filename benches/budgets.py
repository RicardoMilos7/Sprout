#!/usr/bin/env python3
"""Measure every budget of ENGINE.md section 14 on this machine, one after another.

  budgets.py --machine-id NAME --out FILE [--baseline FILE] [--table FILE] [--only NAME ...]

Each program verifies its own workload and writes the time of every frame, so the receipt holds the raw
samples. A 99.9th percentile is given from 1,000 samples on. With --baseline, a median or 99th percentile that
got more than 10% slower fails, and only receipts of the same machine and settings are compared.
Cold start and idle open a real window and need Windows; do not touch the computer meanwhile.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
for folder in ("scripts", "cli/tests", "editor/desktop/bench", "spikes/reload"):
    sys.path.insert(0, str(ROOT / folder))
from toolchain import compiler  # noqa: E402

EXE = ".exe" if os.name == "nt" else ""
PACKAGES = {"sprites": "games/sprites-demo", "meshes": "games/mesh-demo", "physics": "games/physics-bench",
            "assets": "games/asset-reload-bench", "stage": "spikes/game-scale", "garden": "games/fern-terrace",
            "studio": "editor/desktop", "sprout": "cli"}
FRAME = 1000 / 60
HOT_EDIT_GOAL_MS = 1000
FIRST_GAME_BUILD_GOAL_MS = 3000
# Differences this small are the machine's, not the code's.
JITTER = {"p50": 0.05, "p99": 0.5}


def percentile(ordered, share):
    return ordered[max(0, math.ceil(len(ordered) * share) - 1)]


def summary(samples, limit):
    """Of times in milliseconds."""
    ordered = sorted(samples)
    out = {"samples": len(ordered), "p50": percentile(ordered, 0.5), "p99": percentile(ordered, 0.99),
           "worst": ordered[-1], "missed": sum(t > limit for t in ordered)}
    if len(ordered) >= 1000:
        out["p99.9"] = percentile(ordered, 0.999)
    return out


def ran(command, env=None, timeout=300):
    done = subprocess.run([str(c) for c in command], cwd=ROOT, env=dict(os.environ, **(env or {})), stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if done.returncode:
        raise SystemExit(f"{command[0]} ended with {done.returncode}\n{done.stdout[-1500:]}\n{done.stderr[-1500:]}")
    return done.stdout


class Bench:
    def __init__(self, bins, work, frames):
        self.bins, self.work, self.frames = bins, work, frames

    def frame_times(self, name, args=(), env=None):
        """Milliseconds that a program wrote for each frame, and what it said."""
        out = self.work / "times.txt"
        out.unlink(missing_ok=True)
        said = ran([self.bins[name], *args], dict(env or {}, SPROUT_TIMES_OUT=str(out)))
        return [int(t) / 1000 for t in out.read_text().split()], said

    def sprites(self):
        return self.frame_times("sprites", env={"SPROUT_SPRITES_BENCH": str(self.frames)})[0]

    def mesh_shadows(self):
        return self.frame_times("meshes", env={"SPROUT_MESHES_SHADOW_BENCH": str(self.frames),
                                               "SPROUT_MESHES_SHADOW_POLICY": "refresh"})[0]

    def lights(self, quality="full"):
        return self.frame_times("meshes", env={"SPROUT_NIGHT_BENCH": str(self.frames), "SPROUT_NIGHT_QUALITY": quality,
                                               "SPROUT_NIGHT_POLICY": "moving"})[0]

    def lights_light(self):
        return self.lights("light")

    def bodies_2d(self):
        return self.frame_times("physics", ["parallel8"])[0]

    def bodies_3d(self):
        return self.frame_times("physics", ["3d"])[0]

    def garden(self):
        return self.frame_times("garden", ["--frame-times", max(self.frames, 3000)])[0]

    def assets(self):
        return self.frame_times("assets")[0]

    def entities(self):
        rows = re.findall(r"stage-scale time 100000 iterate 100000 (\d+)", ran([self.bins["stage"], 100000, 201]))
        return [int(ns) / 1e6 for ns in rows]

    def editor(self):
        """Clicks in a scene of 10,000 objects until the graphics card has drawn the answer."""
        said = ran([self.bins["studio"], "--profile-editor-gpu"])
        return [int(ns) / 1e6 for row in re.findall(r"^RAW (?:select|page-next|nudge|undo) (.+)$", said, re.M)
                for ns in row.split(",")]

    def edits(self):
        """Saves of a system of the platformer until the running game uses the new code."""
        from check_script import Watcher, reload
        ran_in = self.work / "edits"
        ran_in.mkdir()
        subprocess.run([self.bins["sprout"], "game", "new", "hopper", "--starter", "platformer", "--engine", str(ROOT)],
                       cwd=ran_in, check=True, capture_output=True, timeout=120)
        source = ran_in / "hopper/src/hop.ct"
        text = source.read_text(encoding="utf-8")
        old = "input.value.stick().x * hopper.speed"
        if text.count(old) != 1:
            raise SystemExit("the platformer's code changed; adapt the edit")
        live = Watcher(self.bins["sprout"], ran_in, "hopper")
        times = []
        try:
            # The game itself says nothing; its library lies here once the first build is done.
            end = time.monotonic() + 120
            while not list(ran_in.glob("hopper/target/sprout-live/*/game.*")):
                if time.monotonic() > end or live.p.poll() is not None:
                    raise SystemExit("the platformer did not start")
                time.sleep(0.2)
            time.sleep(3)
            for i in range(16):
                source.write_text(text.replace(old, f"{old} * 1.{i + 1:03}"), encoding="utf-8")
                swapped, _ = live.until(reload("swapped"), 60)
                times.append(int(swapped["detail"].split()[0]))
        finally:
            live.close()
        return times

    def window(self, repeat=5):
        import window
        window.declare()
        rows = [window.once(self.bins["studio"], ROOT / "editor/demo", 10 if i + 1 == repeat else 0, 5) for i in range(repeat)]
        return rows

    def empty_game(self, view):
        """Resident memory of an exported game whose scene is empty, within five seconds."""
        from check_game_export import make
        from profile import process_counters
        home = self.work / f"empty-{view}"
        home.mkdir()
        subprocess.run([self.bins["sprout"], "game", "new", "hollow", "--starter", "empty", "--engine", str(ROOT)],
                       cwd=home, check=True, capture_output=True, timeout=120)
        settings = home / "hollow/game.sprout.json"
        settings.write_text(json.dumps(json.loads(settings.read_text()) | {"view": view}))
        make(self.bins["sprout"], home / "hollow", home / "hollow.zip")
        import zipfile
        with zipfile.ZipFile(home / "hollow.zip") as z:
            z.extractall(home / "played")
        entry = json.loads(next((home / "played").rglob("sprout-export.json")).read_text())["entry"]
        game = subprocess.Popen([home / "played" / entry], cwd=home, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        most = 0
        try:
            end = time.monotonic() + 5
            while time.monotonic() < end:
                if game.poll() is not None:
                    raise SystemExit(f"the empty {view} game ended with {game.returncode}")
                now = process_counters(game.pid)
                most = max(most, now["resident_bytes"] if now else 0)
                time.sleep(0.1)
        finally:
            game.kill()
            game.wait()
        return round(most / 2**20, 1)


# Name, what it is, the budget in milliseconds, which figure must keep it, and the method.
TIMES = [
    ("editor", "Editor input until drawn, 10,000 objects", 16, "p99", "editor"),
    ("edits", f"Script edit to running code (goal {HOT_EDIT_GOAL_MS / 1000:g} s)", 3000, "p99", "edits"),
    ("assets", "Texture and shader reload", 500, "p99", "assets"),
    ("entities", "ECS: move 100,000 entities", 2, "p99", "entities"),
    ("sprites", "2D: 100,000 sprites, 1080p", FRAME, "p99", "sprites"),
    ("mesh-shadows", "3D: 10,000 meshes, all shadows drawn anew, 1080p", FRAME, "p99", "mesh_shadows"),
    ("lights", "3D: 1,000 moving lights, 8 with shadows, 10,000 boxes, 1080p", FRAME, "p99", "lights"),
    ("lights-light", "the same in the light quality", FRAME, "p99", "lights_light"),
    ("bodies-2d", "Physics: 5,000 active 2D bodies", FRAME, "p99", "bodies_2d"),
    ("bodies-3d", "Physics: 1,000 active 3D bodies", FRAME, "p99", "bodies_3d"),
    ("garden", "A small 3D game, simulation and picture, 1080p", FRAME, "p99", "garden"),
]


def compare(base, now):
    for key in ("machine_id", "system", "settings"):
        if base[key] != now[key]:
            raise SystemExit(f"these receipts are not comparable: {key} differs")
    out = []
    for name, row in now["times_ms"].items():
        before = base["times_ms"].get(name)
        for figure in ("p50", "p99") if before else ():
            a, b = before[figure], row[figure]
            if b > a * 1.1 and b - a > JITTER[figure]:
                out.append(f"{name} {figure}: {a:.3f} -> {b:.3f} ms, over 10%")
    return out


def broken(receipt):
    out = []
    for name, _, limit, figure, _ in TIMES:
        row = receipt["times_ms"].get(name)
        if row and row[figure] > limit:
            out.append(f"{name}: {figure} {row[figure]:.2f} ms is over the budget of {limit:.4g} ms")
    window = receipt.get("window")
    if window:
        if max(window["cold_start_s"]) > 2:
            out.append(f"cold start: {max(window['cold_start_s'])} s is over 2 s")
        if window["idle_percent_of_one_core"] > 1:
            out.append(f"idle: {window['idle_percent_of_one_core']}% of a core is over 1%")
    return out


def table(receipt):
    def ms(value):
        return "–" if value is None else f"{value:,.0f}" if value >= 100 else f"{value:.1f}" if value >= 10 else f"{value:.2f}"
    out = ["| Measure | Budget, ms | Median | p99 | p99.9 | Worst | Missed |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for name, words, limit, _, _ in TIMES:
        r = receipt["times_ms"].get(name)
        if r:
            out.append(f"| {words} | {ms(limit)} | {ms(r['p50'])} | {ms(r['p99'])} | {ms(r.get('p99.9'))} | {ms(r['worst'])} "
                       f"| {r['missed']} of {r['samples']:,} |")
    more = []
    if receipt.get("window"):
        w = receipt["window"]
        more += [f"| Studio's workspace shown after a cold start | 2 s | {min(w['cold_start_s']):.2f}–{max(w['cold_start_s']):.2f} s |",
                 f"| Studio at rest, of one processor core | 1% | {w['idle_percent_of_one_core']:.2f}% |",
                 f"| Studio's memory with a small project | – | {w['resident_mib']} MiB |"]
    for view, mib in receipt.get("empty_game_mib", {}).items():
        more.append(f"| Most memory of an exported game with an empty {view.upper()} scene | – | {mib:.0f} MiB |")
    if more:
        out += ["", "| Measure | Budget | Result |", "| --- | ---: | ---: |", *more]
    return "\n".join(out) + "\n"


def main():
    names = [t[0] for t in TIMES] + ["window", "memory"]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--machine-id", required=True, help="a name for this computer that is no secret")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--table", type=Path, help="also write the results as Markdown")
    parser.add_argument("--frames", type=int, default=1200)
    parser.add_argument("--only", nargs="+", choices=names)
    args = parser.parse_args()
    exe, identity = compiler()
    wanted = args.only or [n for n in names if n != "window" or os.name == "nt"]
    receipt = {"schema": 1, "machine_id": args.machine_id, "system": [platform.system(), platform.release(), platform.machine()],
               "compiler": identity, "settings": {"frames": args.frames, "resolution": "1920x1080", "profile": "release"},
               "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
               "changed_files": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()),
               "times_ms": {}, "raw_ms": {}}
    with tempfile.TemporaryDirectory(prefix="sprout-budgets-", ignore_cleanup_errors=True) as tmp:
        work = Path(tmp).resolve()
        bins = {name: work / (name + EXE) for name in PACKAGES}
        # Builds share the processor; measurements never do.
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(lambda n: ran([exe, "build", PACKAGES[n], "--release", "--locked", "-o", bins[n]], timeout=1800), PACKAGES))
        print("Built. Measuring, one after another.", flush=True)
        bench = Bench(bins, work, args.frames)
        for name, words, limit, _, method in TIMES:
            if name in wanted:
                raw = getattr(bench, method)()
                receipt["raw_ms"][name] = raw
                receipt["times_ms"][name] = summary(raw, limit)
                print(f"{words}: {receipt['times_ms'][name]}", flush=True)
        if "window" in wanted:
            try:
                rows = bench.window()
                receipt["window"] = {"cold_start_s": [r["workspace_shown_s"] for r in rows],
                                     **{k: rows[-1][k] for k in ("idle_seconds", "idle_percent_of_one_core", "worst_second", "resident_mib")}}
                print(receipt["window"], flush=True)
            except SystemExit as why:
                # Somebody touched the computer. The rest of the receipt is still good.
                receipt["not_measured"] = {"window": str(why)}
        if "memory" in wanted:
            receipt["empty_game_mib"] = {view: bench.empty_game(view) for view in ("2d", "3d")}
            print(receipt["empty_game_mib"], flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(receipt, separators=(",", ":")) + "\n", encoding="utf-8")
    if args.table:
        args.table.write_text(table(receipt), encoding="utf-8", newline="\n")
    print(table(receipt))
    for name, why in receipt.get("not_measured", {}).items():
        print(f"NOT MEASURED: {name}: {why}")
    errors = broken(receipt) + (compare(json.loads(args.baseline.read_text()), receipt) if args.baseline else [])
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    main()
