#!/usr/bin/env python3
"""Build real Carrot artifacts and exercise the same loaded host for every measured reload."""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import queue
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from measure import assert_live_image, usage

ROOT = Path(__file__).resolve().parent
EXT = {"win32": ".dll", "darwin": ".dylib", "linux": ".so"}[sys.platform]
EXE = ".exe" if os.name == "nt" else ""


def require(condition: bool, why: str) -> None:
    if not condition:
        raise AssertionError(why)


def compiler(cli: str, *args: object, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run([cli, *(str(a) for a in args)], check=check, timeout=300,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def build(cli: str, project: Path, output: Path, release: bool, success: bool = True) -> None:
    args = ["build", project, "-o", output]
    if release:
        args.insert(1, "--release")
    p = compiler(cli, *args, check=False)
    if success:
        require(p.returncode == 0 and output.is_file(), f"{project}: {p.stdout}{p.stderr}")
    else:
        require(p.returncode != 0 and "i32" in p.stderr and not output.exists(),
                f"expected a real failed Carrot build without an artifact: {p.stderr}")


def fixture(directory: Path, name: str, source: str, game: str | None = None) -> Path:
    project = directory / name
    (project / "src").mkdir(parents=True)
    (project / "carrot.toml").write_text(
        f'[package]\nname = "sprout_probe_{name}"\nversion = "0.1.0"\nedition = "2027"\n'
        '[lib]\nkind = "shared"\n', encoding="utf-8")
    (project / "src/lib.ct").write_text(source, encoding="utf-8")
    if game is not None:
        (project / "src/game.ct").write_text(game, encoding="utf-8")
    return project


def once(source: str, old: str, new: str) -> str:
    require(source.count(old) == 1, f"fixture no longer has one {old!r}; update test")
    return source.replace(old, new)


class Peer:
    """Time-bounded IPC; kill and reap even if a candidate hangs or crashes mid-frame."""

    def __init__(self, host: Path, initial: Path, err_path: Path):
        self.err_path = err_path
        self.stderr = err_path.open("w", encoding="utf-8")
        self.p = subprocess.Popen([str(host), str(initial)], text=True, encoding="utf-8",
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.stderr)
        self.replies = queue.Queue()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        for line in self.p.stdout:
            self.replies.put(line.rstrip("\r\n"))
        self.replies.put(None)

    def recv(self) -> str:
        try:
            reply = self.replies.get(timeout=30)
        except queue.Empty as err:
            raise RuntimeError("frame reply timed out") from err
        if reply is None:
            raise RuntimeError(f"game exited early: {self.err_path.read_text(errors='replace')}")
        return reply

    def send(self, command: object) -> str:
        text = str(command)
        require("\n" not in text and "\r" not in text, "newline in staged path")
        self.p.stdin.write(text + "\n")
        self.p.stdin.flush()
        return self.recv()

    def close(self):
        if self.p.poll() is None:
            self.p.kill()
        self.p.wait(timeout=10)
        self.reader.join(timeout=5)
        self.p.stdin.close()
        self.p.stdout.close()
        self.stderr.close()


def median_delta(values: list[int]) -> float:
    n = max(1, len(values) // 4)
    return statistics.median(values[-n:]) - statistics.median(values[:n])


def darwin_control(args, temp: Path, artifacts: dict[int, Path]) -> list[dict]:
    """The memory of a bare C program that swaps the same images the same number of times.

    dyld keeps a little for every path it ever loaded. Without this the soak could
    not tell that apart from a leak in the Carrot host.
    """
    program = temp / "control"
    subprocess.run(["cc", "-O1", "-Wall", "-Werror", "-o", str(program), str(ROOT / "control.c")],
                   check=True, timeout=120)
    staged = temp / "control games"
    staged.mkdir()
    active = staged / f"generation-0{EXT}"
    shutil.copyfile(artifacts[1], active)
    p = Peer(program, active, temp / "control.stderr")
    samples = []
    try:
        require(p.recv() == "READY", "control: initial image failed")
        for generation in range(1, args.warmup + args.cycles + 1):
            candidate = staged / f"generation-{generation}{EXT}"
            shutil.copyfile(artifacts[2 if generation % 2 else 1], candidate)
            require(p.send(candidate) == "SWAPPED", "control: swap failed")
            if sys.platform == "darwin":
                require(p.send(f"!dyld {active}") == "UNMAPPED", f"control: dyld retained {active}")
                require(p.send(f"!dyld {candidate}") == "MAPPED", f"control: dyld lost {candidate}")
            active.unlink()
            active = candidate
            require(p.send("!tick").startswith("TICK "), "control: tick failed")
            measured = generation - args.warmup
            if measured >= 0 and (measured % 10 == 0 or measured == args.cycles):
                samples.append({"cycle": measured, **usage(p.p.pid)})
        require(p.send("!quit") == "BYE" and p.p.wait(timeout=10) == 0, "control: unclean shutdown")
    finally:
        p.close()
    return samples


def run(args, temp: Path) -> dict:
    suffix = "release" if args.release else "debug"
    staged = temp / "staged games"
    staged.mkdir()
    host = temp / ("sprout_reload_host" + EXE)
    start = time.perf_counter()
    build(args.carrot, ROOT / "host", host, args.release)
    artifacts = {}
    for version in (1, 2):
        binary = temp / f"game-v{version}{EXT}"
        build(args.carrot, ROOT / f"v{version}", binary, args.release)
        artifacts[version] = binary
    build_time = time.perf_counter() - start
    v2 = (ROOT / "v2/src/lib.ct").read_text()
    v2_game = (ROOT / "v2/src/game.ct").read_text()
    bad_sources = {
        "mismatch": ("c fn sprout_abi_version(): i32 { 999 }", "unsupported ABI 999", None),
        "missing": ("c fn sprout_abi_version(): i32 { 1 }", "sprout_field_count", None),
        "duplicate": (v2, "duplicate field name", once(v2_game, '1 => "power"', '1 => "lives"')),
        "reject": (once(v2, "c fn sprout_write(", "priv fn old_write(")
                   + "\nc fn sprout_write(slot: i32, value: i32): i32 { 0 }\n",
                   "migration rejected field", v2_game),
    }
    invalid = {}
    for name, (source, message, game) in bad_sources.items():
        binary = staged / (name + EXT)
        build(args.carrot, fixture(temp, name, source, game), binary, args.release)
        invalid[name] = (binary, message)
    initial = staged / ("generation-0" + EXT)
    shutil.copyfile(artifacts[1], initial)
    score, active_version, active = 10, 1, initial
    p = Peer(host, initial, temp / "host.stderr")
    try:
        require(p.recv() == "READY", "initial image failed")
        def tick():
            nonlocal score
            score += 1 if active_version == 1 else 3
            # Every load of v2 introduces new power=42. The first tick advances it to 43.
            power = -1 if active_version == 1 else 43
            got = p.send("!tick")
            require(got == f"TICK {score} 7 {power}", f"wrong code/state after swap: {got}")
        tick()
        # The old image actually runs on either side of a compiler failure in the same process;
        # the controller must never publish an invalid/no artifact to the host.
        build(args.carrot, fixture(temp, "broken", 'c fn bad(): i32 { "not an i32" }\n'),
              staged / ("broken" + EXT), args.release, success=False)
        tick()
        for candidate, fragment in [
            (active, "fresh filename"), (staged / ("absent" + EXT), "cannot load"),
            *invalid.values(),
        ]:
            reply = p.send(candidate)
            require(reply.startswith("KEPT ") and fragment in reply, f"unexpected diagnostic: {reply}")
            tick()
            assert_live_image(p.p.pid, staged, active)
        for binary, _ in invalid.values():
            binary.unlink()
        periods, samples = [], []
        checked_mappings = 0
        start = time.perf_counter()
        for generation in range(1, args.warmup + args.cycles + 1):
            version = 2 if active_version == 1 else 1
            candidate = staged / f"generation-{generation}{EXT}"
            shutil.copyfile(artifacts[version], candidate)
            reply = p.send(candidate).split()
            require(len(reply) == 2 and reply[0] == "SWAPPED", f"swap failed: {reply}")
            # On Windows, unlink fails if FreeLibrary did not release this uniquely named DLL.
            if sys.platform == "darwin":
                require(p.send(f"!dyld {active}") == "UNMAPPED", f"dyld retained {active}")
                require(p.send(f"!dyld {candidate}") == "MAPPED", f"dyld lost {candidate}")
            active.unlink()
            active, active_version = candidate, version
            tick()
            checked_mappings += int(assert_live_image(p.p.pid, staged, active))
            measured = generation - args.warmup
            if measured > 0:
                periods.append(int(reply[1]))
            if measured >= 0 and (measured % 10 == 0 or measured == args.cycles):
                samples.append({"cycle": measured, **usage(p.p.pid)})
        wall = time.perf_counter() - start
        require(p.send("!quit") == "BYE" and p.p.wait(timeout=10) == 0, "unclean host shutdown")
        active.unlink()
    finally:
        p.close()
    keys = [k for k in samples[0] if k != "cycle"]
    stats = {}
    for key in keys:
        values = [s[key] for s in samples]
        stats[key] = {"start": values[0], "end": values[-1], "min": min(values), "max": max(values),
                      "first_to_last_quarter_median_delta": median_delta(values)}
    ordered = sorted(periods)
    report = {
        "profile": suffix, "target": platform.platform(), "arch": platform.machine(),
        "carrot": compiler(args.carrot, "--version").stdout.strip(), "pid": p.p.pid,
        "warmup_swaps": args.warmup, "measured_swaps": len(periods), "final_score": score,
        "failure_probes": ["real compiler failure", "same path", "missing path", *invalid],
        "linux_exact_live_image_checks": checked_mappings,
        "darwin_dyld_pair_checks": args.warmup + args.cycles if sys.platform == "darwin" else 0,
        "retired_artifacts_removed": args.warmup + args.cycles,
        "build_seconds_including_cache": round(build_time, 4), "soak_wall_seconds_including_warmup": round(wall, 4),
        "host_swap_us": {"p50": statistics.median(ordered) / 1000,
                         "p99": ordered[math.ceil(0.99 * len(ordered)) - 1] / 1000,
                         "worst": max(ordered) / 1000},
        "memory_kib": stats, "memory_samples": samples,
    }
    if sys.platform == "darwin":
        control = darwin_control(args, temp, artifacts)
        report["control_memory_samples"] = control
        report["control_median_delta_kib"] = {k: median_delta([s[k] for s in control]) for k in keys}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--carrot", default=os.environ.get("CARROT", "carrot"))
    parser.add_argument("--cycles", type=int, default=1000)
    parser.add_argument("--warmup", type=int, default=64)
    parser.add_argument("--release", action="store_true")
    parser.add_argument("--json", type=Path, help="write all raw, labeled memory samples")
    args = parser.parse_args()
    require(args.cycles > 0 and args.warmup >= 1, "cycles and warmup must both be positive")
    with tempfile.TemporaryDirectory(prefix="sprout-reload-") as directory:
        report = run(args, Path(directory).resolve())
    if os.environ.get("GITHUB_ACTIONS") == "true":
        # Public run identity ties all six matrix reports to the same checkout.
        report["ci"] = {"repository": os.environ["GITHUB_REPOSITORY"], "commit": os.environ["GITHUB_SHA"],
                        "run_id": os.environ["GITHUB_RUN_ID"], "attempt": os.environ["GITHUB_RUN_ATTEMPT"]}
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if not k.endswith("memory_samples")}, indent=2))
    if args.cycles >= 1000:
        # Resident accounting is page-granular and system allocators settle over the first
        # thousand or so swaps. Report the full curve; an increasing median by more than 32 KiB
        # between the first and the last quarter fails the soak on each metric. The hosted gate
        # makes 10,000 swaps after 1,000 of warmup, where even 5 bytes a swap would exceed it.
        # On macOS that is beyond what a C program gains from the same loads and unloads.
        control = report.get("control_median_delta_kib", {})
        for key, stats in report["memory_kib"].items():
            require(stats["first_to_last_quarter_median_delta"] - control.get(key, 0) <= 32,
                    f"{key} shows growth; preserve the report and investigate")


if __name__ == "__main__":
    main()
