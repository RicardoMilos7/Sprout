"""Fly over a world whose content comes from disk, once for each platform budget.

Every lane is a new process. It takes 15 s: 1800 frames that start 8.3 ms apart,
so the disk gets half the time it would have at 60 frames a second. The files
(0.8 GB, or 60 MB with --small) are made once and kept in --content.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
from pathlib import Path

LANES = {
    "desktop-high": ("desktop-high", 0),
    "desktop-low": ("desktop-low", 0),
    "mobile": ("mobile", 0),
    "web": ("web", 0),
    # Too slow for this flight on purpose: content comes late, frames do not.
    "web-slow-disk": ("web", 25),
}
FRAMES = 1800


def fields(line: str) -> dict[str, str]:
    return dict(p.split("=", 1) for p in line.split()[1:])


def at(values: list[int], q: float) -> float:
    return round(sorted(values)[math.ceil(q * len(values)) - 1] / 1e6, 3)


def peak_memory(child: subprocess.Popen) -> int | None:
    """Most memory the finished child had at once. Call instead of wait()."""
    if os.name != "nt":
        _, status, usage = os.wait4(child.pid, 0)
        child.returncode = os.waitstatus_to_exitcode(status)
        return usage.ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("peak", "now", "a", "b", "c", "d", "page", "peak_page")]

    child.wait()
    got = Counters(cb=ctypes.sizeof(Counters))
    ask = ctypes.WinDLL("psapi").GetProcessMemoryInfo
    ask.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    return got.peak if ask(int(child._handle), ctypes.byref(got), got.cb) else None


def lane(binary: Path, env: dict[str, str], name: str, small: bool, scratch: Path) -> dict:
    preset, latency = LANES[name]
    env = dict(env, SPROUT_WORLD_PLATFORM=preset, SPROUT_WORLD_LATENCY_MS=str(latency))
    log = scratch / f"{name}.log"
    with log.open("wb") as out:
        child = subprocess.Popen([str(binary)], stdout=out, env=env)
        memory = peak_memory(child)
    if child.returncode:
        raise SystemExit(f"{name}: the crossing ended with {child.returncode}")
    return read_lane(log.read_text(encoding="utf-8"), name, memory)


def read_lane(text: str, name: str, memory: int | None = None) -> dict:
    lines = text.splitlines()
    times = [fields("x " + l) for l in lines if l.startswith("frame_ns=")]
    frame = [int(t["frame_ns"]) for t in times]
    stream = [int(t["stream_ns"]) for t in times]
    done = [l for l in lines if l.startswith("WORLD_CONTENT ")]
    if len(done) != 1 or len(frame) != FRAMES or min(frame) <= 0:
        raise ValueError(f"{name}: missing or damaged samples")
    got = {k: v if k == "platform" else int(v) for k, v in fields(done[0]).items()}
    budgets = {}
    for l in lines:
        if l.startswith("WORLD_BUDGET "):
            b = fields(l)
            budgets[b["category"]] = dict(peak=int(b["peak"]), cap=int(b["cap"]))
    if len(budgets) != 4 or any(b["peak"] > b["cap"] or b["peak"] == 0 for b in budgets.values()):
        raise ValueError(f"{name}: a budget was passed or never used: {budgets}")
    if got["requested"] != got["delivered"] + got["cancelled"] or not got["delivered"]:
        raise ValueError(f"{name}: files went missing: {got}")
    near = {k: round(got[f"near_{k}"] / got["near_all"], 4)
            for k in ("textures", "meshes", "animation", "audio")}
    return dict(
        lane=name, adapter=next(l for l in lines if l.startswith("WORLD_CONTENT_ADAPTER ")).split(" ", 1)[1],
        frame_ms={k: at(frame, q) for k, q in (("p50", .5), ("p99", .99), ("p99.9", .999), ("worst", 1))},
        streaming_ms={k: at(stream, q) for k, q in (("p50", .5), ("p99", .99), ("p99.9", .999), ("worst", 1))},
        missed_60hz=sum(n > 16_666_667 for n in frame), budgets=budgets, best_quality_near=near,
        plain_near=round(got["plain_near"] / got["near_all"], 4),
        frames_until_complete=[got["wait_start"], got["wait_jump1"], got["wait_jump2"]],
        process_peak_bytes=memory, counts=got, frames_ns=frame, streaming_ns=stream)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--content", type=Path, required=True, help="folder for the made files; reused when complete")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--small", action="store_true", help="a sixteenth of all bytes and budgets")
    parser.add_argument("--only", choices=LANES, action="append")
    parser.add_argument("--machine-id")
    parser.add_argument("--max-worst-ms", type=float, help="fail over this; only for a computer you know")
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    content = args.content.resolve()
    env = dict(os.environ, SPROUT_WORLD_CONTENT=str(content))
    env.pop("SPROUT_WORLD_SMALL", None)
    if args.small:
        env["SPROUT_WORLD_SMALL"] = "1"
    if not (content / "files.txt").is_file():
        subprocess.run([str(binary)], env=dict(env, SPROUT_WORLD_COOK="1"), check=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    runs = []
    for name in args.only or LANES:
        run = lane(binary, env, name, args.small, content)
        runs.append(run)
        print(f"{name}: frame {run['frame_ms']} streaming {run['streaming_ms']} missed={run['missed_60hz']} "
              f"near={run['best_quality_near']} complete after {run['frames_until_complete']} frames", flush=True)
    doc = dict(machine=args.machine_id, platform=platform.platform(), small=args.small,
               binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(), runs=runs)
    args.out.write_text(json.dumps(doc, separators=(",", ":")) + "\n", encoding="utf-8")
    worst = max(r["frame_ms"]["worst"] for r in runs)
    if args.max_worst_ms is not None and worst > args.max_worst_ms:
        raise SystemExit(f"the worst frame took {worst} ms, over {args.max_worst_ms}")


if __name__ == "__main__":
    main()
