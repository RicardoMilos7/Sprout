"""Require zero extra allocations/bytes for 10,000 frames over identical setup."""
import json
import os
import subprocess

from toolchain import ROOT, compiler


def check_case(exe, arguments, setup, hot, *, max_allocs=None, max_bytes=None, rounds="10k"):
    cmd = [exe, "test", *arguments, "--release", "--locked", "--format", "json", "--metrics"]
    env = dict(os.environ, CARROT_NO_VERDICT_CACHE="1")
    if max_allocs is not None:
        cmd += ["--max-heap-allocs", str(max_allocs), "--max-heap-bytes", str(max_bytes)]
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=env)
    if result.returncode:
        raise SystemExit(result.stderr + result.stdout)
    rows = {}
    for line in result.stdout.splitlines():
        event = json.loads(line)
        if event["event"] == "test_passed" and not event.get("cached", False):
            rows[event["name"]] = event["metrics"]
    if set(rows) != {setup, hot}:
        raise SystemExit("missing fresh metrics: " + result.stdout)
    for key in ("heap_allocs", "heap_bytes"):
        before, after = rows[setup][key], rows[hot][key]
        if not isinstance(before, int) or before <= 0 or before != after:
            raise SystemExit(f"{hot}: {key}: setup={before}, setup+{rounds}={after}; expected equal positive counters")
        print(f"{hot}: {key}: setup={before}, setup+{rounds}={after}, extra=0")


def check():
    exe, _ = compiler()
    check_case(exe, ["packages/core", "--test", "frame_churn"],
               "reserved only", "reserved plus ten thousand frames")
    check_case(exe, ["games/replay", "replay hot loop", "--lib"],
               "replay hot loop setup", "replay hot loop setup plus ten thousand frames")

    check_case(exe, ["packages/animation", "skinning allocation probe", "--lib"],
               "skinning allocation probe one frame", "skinning allocation probe one thousand frames",
               rounds="1000 frames")

    # Real worker threads: claim, completion and wake-up must reuse their storage.
    check_case(exe, ["packages/jobs", "parallel allocation probe", "--lib"],
               "parallel allocation probe one frame", "parallel allocation probe one hundred frames",
               rounds="100 frames")
    check_case(exe, ["packages/schedule", "--test", "frame_cost", "native setup"],
               "native setup and one frame", "native setup and one thousand frames",
               rounds="1000 frames")
    check_case(exe, ["packages/schedule", "--test", "frame_cost", "inline setup"],
               "inline setup and one frame", "inline setup and one thousand frames",
               rounds="1000 frames")
    # The caps bound setup itself, not only the growth after it. A batch holds
    # its jobs and results, and one byte a slot for the worker that ran it. Input
    # keeps with each control whether a modifier change released its chord.
    check_case(exe, ["packages/jobs", "serial allocation probe", "--lib"],
               "serial allocation probe one frame", "serial allocation probe one hundred frames",
               max_allocs=3, max_bytes=4225, rounds="100 frames")
    check_case(exe, ["packages/input", "input allocation probe", "--lib"],
               "input allocation probe one frame", "input allocation probe one thousand frames",
               max_allocs=5, max_bytes=27552, rounds="1000 frames")
    check_case(exe, ["packages/input", "named input edge allocation probe", "--lib"],
               "named input edge allocation probe one tick", "named input edge allocation probe one thousand ticks",
               rounds="1000 ticks")
    check_case(exe, ["packages/audio", "audio allocation probe", "--lib"],
               "audio allocation probe one block", "audio allocation probe one thousand blocks",
               max_allocs=31, max_bytes=15240, rounds="1000 blocks")

    check_case(exe, ["packages/audio", "reusable stream allocation probe", "--lib"],
               "reusable stream allocation probe one generation", "reusable stream allocation probe one thousand generations",
               max_allocs=30, max_bytes=12176, rounds="1000 stream generations")


if __name__ == "__main__":
    check()
