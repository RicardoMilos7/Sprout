#!/usr/bin/env python3
"""Measure save-to-first-running-frame through the actual Sprout CLI.

Use a separately built, pinned Sprout CLI. Never edit the checked-out games.
--strict-goals applies the reference-PC targets to the resulting measurements.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

from budgets import FIRST_GAME_BUILD_GOAL_MS, HOT_EDIT_GOAL_MS

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "cli/tests"), str(ROOT / "scripts")]
from check_script import Watcher, logged, reload  # noqa: E402
from toolchain import compiler  # noqa: E402

DEFAULT_GAMES = ("hop-demo", "realm-demo")
PROBE = """//! Generated for this temporary benchmark game only.
priv use sprout_game.{{Log, system}}

#[system]
fn sprout_reload_probe(log: Log) {{
    log.info("Sprout reload probe {:04d}")
}}
"""
NUMBER = r"[0-9]+(?:\.[0-9]+)?"
PHASE = re.compile(
    rf"^sprout reload phase (scan-before|scan-after|glue|compiler|parse and check|codegen|link|load|start|snapshot|restore|swap): ({NUMBER}) (ms|ns)$")
LIBRARY = re.compile(rf"^sprout reload phase library code `([\w-]+)`: ({NUMBER}) ms$")


def phases(text: str, final: str) -> dict[str, float]:
    found = {}
    for line in text.splitlines():
        match = PHASE.fullmatch(line)
        if match:
            name, number, unit = match.groups()
            if name in found:
                raise ValueError(f"duplicate {name} phase in one build")
            found[name] = float(number) / (1e6 if unit == "ns" else 1)
    needed = {"glue", "compiler", "parse and check", "codegen", "link", "load", final}
    if needed - found.keys():
        raise ValueError(f"missing compiler/reload timings {needed - found.keys()}:\n{text[-2500:]}")
    return found


def library_phases(text: str) -> dict[str, float]:
    # Each entry is actual compiler work, not a sum to add to parse and check:
    # library phases can be nested in a compiler-reported outer phase.
    found = {}
    for line in text.splitlines():
        match = LIBRARY.fullmatch(line)
        if match:
            name, number = match.groups()
            found[name] = found.get(name, 0) + float(number)
    return found


def build_receipt(began: int, trace, final: str):
    wall = (time.perf_counter_ns() - began) / 1e6
    text = trace.read()
    return {"wall": wall, "phases": phases(text, final), "libraryCode": library_phases(text)}


def prepare(source: Path, work: Path) -> Path:
    game = work / source.name
    shutil.copytree(source, game, ignore=shutil.ignore_patterns("target", "exports", ".sprout*"))
    manifest = game / "carrot.toml"
    original = manifest.read_text(encoding="utf-8")
    manifest.write_text(original.replace("../../packages", (ROOT / "packages").as_posix()), encoding="utf-8")
    return game


def sample(binary: Path, game: Path, count: int, env: dict) -> dict:
    probe = game / "src/sprout_reload_probe.ct"
    probe.write_text(PROBE.format(0), encoding="utf-8")
    log = game.parent / f"{game.name}.trace"
    collected = []
    first = None
    with log.open("w", encoding="utf-8") as stderr, log.open("r", encoding="utf-8") as trace:
        began = time.perf_counter_ns()
        watcher = Watcher(binary, game.parent, str(game), errors=stderr, env={**env, "SPROUT_BUILD_TRACE": "1"})
        try:
            watcher.until(logged("Sprout reload probe 0000"), seconds=300)
            first = build_receipt(began, trace, "start")
            for revision in range(1, count + 1):
                began = time.perf_counter_ns()
                probe.write_text(PROBE.format(revision), encoding="utf-8")
                swapped, _ = watcher.until(reload("swapped"), seconds=180)
                watcher.until(logged(f"Sprout reload probe {revision:04d}"), seconds=15)
                recorded = build_receipt(began, trace, "swap")
                recorded["detectedToSwap"] = int(swapped["detail"].split()[0])
                collected.append(recorded)
        except (AssertionError, ValueError) as why:
            raise ValueError(f"{game.name}: {why}\n{trace.read()[-4000:]}") from why
        finally:
            watcher.close()
    return {"firstRunningFrame": first, "editMedian": statistics.median(x["wall"] for x in collected),
            "editWorst": max(x["wall"] for x in collected), "edits": collected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sprout", type=Path)
    parser.add_argument("--game", choices=DEFAULT_GAMES, action="append")
    parser.add_argument("--edits", type=int, default=8)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--machine-id", required=True, help="nonsecret identity of the measured machine")
    parser.add_argument("--strict-goals", action="store_true", help="fail if reference-PC latency targets are missed")
    args = parser.parse_args()
    if not (1 <= args.edits <= 256):
        parser.error("--edits must be 1..256")
    selected = args.game or list(DEFAULT_GAMES)
    if len(set(selected)) != len(selected):
        parser.error("select each game at most once")
    exe, receipt = compiler()
    results = {}
    with tempfile.TemporaryDirectory(prefix="sprout-reload-profile-", ignore_cleanup_errors=True) as folder:
        work = Path(folder)
        # Clean and independent Carrot cache for the first game, then retain it
        # when testing a first load/edit of the next game's source.
        env = {k: v for k, v in os.environ.items() if k not in ("CARROT_STD_CACHE_DIR", "CARROT_TARGET_DIR")}
        env.update(CARROT_BIN=exe, CARROT_HOME=str(work / "cache"), CARROT_OFFLINE="1",
                   CARROT_NO_VERDICT_CACHE="1", CARROT_COLOR="never")
        # LiveScripts executes "carrot", not the optional path used above for
        # the version check. Measure the same compiler we put in the receipt.
        env["PATH"] = str(Path(exe).parent) + os.pathsep + env.get("PATH", "")
        selected_compiler = shutil.which("carrot", path=env["PATH"])
        if not selected_compiler or not Path(exe).samefile(selected_compiler):
            raise SystemExit("Put the pinned carrot binary (named carrot) on PATH.")
        for name in selected:
            results[name] = sample(args.sprout.resolve(), prepare(ROOT / "games" / name, work), args.edits, env)
            stats = results[name]
            print(f"{name}: first frame {stats['firstRunningFrame']['wall']:.1f} ms; "
                  f"edit median {stats['editMedian']:.1f} ms; worst {stats['editWorst']:.1f} ms", flush=True)
    answer = {"schema": 1, "machine": args.machine_id, "os": list(platform.uname()[:3]),
              "compiler": receipt, "engineRevision": subprocess.check_output(
                  ["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip(),
              "coldGameOrder": selected, "games": results,
              "goals": {"editMedianMs": HOT_EDIT_GOAL_MS, "firstRunningFrameMs": FIRST_GAME_BUILD_GOAL_MS}}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(answer, indent=2) + "\n", encoding="utf-8")
    if args.strict_goals:
        for name, result in results.items():
            if result["editMedian"] >= HOT_EDIT_GOAL_MS or result["firstRunningFrame"]["wall"] >= FIRST_GAME_BUILD_GOAL_MS:
                raise SystemExit(f"{name}: missed reference-PC reload goals; see {args.out}")


if __name__ == "__main__":
    main()
