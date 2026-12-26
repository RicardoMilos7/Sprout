"""Require zero extra allocations/bytes for 10,000 frames over identical setup."""
import json
import os
import subprocess
import sys

from toolchain import ROOT, compiler


def check_case(exe, arguments, setup, hot, *, single_unit=False, max_allocs=None, max_bytes=None, rounds="10k"):
    cmd = [exe, "test", *arguments, "--release", "--locked", "--format", "json", "--metrics"]
    env = dict(os.environ, CARROT_NO_VERDICT_CACHE="1")
    if max_allocs is not None:
        cmd += ["--max-heap-allocs", str(max_allocs), "--max-heap-bytes", str(max_bytes)]
    if single_unit:
        # BLOCKED(carrot#2126): the compiler omits counters on some multi-unit test
        # binaries. Instrument the same sources as one unit; never treat null as 0.
        env.update(CARROT_CODEGEN_UNITS="1", CARROT_DIRECT_ARCHIVES="0")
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
    # BLOCKED(carrot#2120): the workspace -p path ignores --test selection.
    check_case(exe, ["packages/core", "--test", "frame_churn"],
               "reserved only", "reserved plus ten thousand frames")
    check_case(exe, ["games/replay", "replay hot loop", "--lib"],
               "replay hot loop setup", "replay hot loop setup plus ten thousand frames", single_unit=True)

    check_case(exe, ["packages/animation", "skinning allocation probe", "--lib"],
               "skinning allocation probe one frame", "skinning allocation probe one thousand frames",
               single_unit=True, rounds="1000 frames")

    if sys.platform.startswith("linux"):
        # Native workers still have a real allocation blocker (carrot#2125).
        # This checks only the reusable serial path; no parallel claim.
        check_case(exe, ["packages/jobs", "serial allocation probe", "--lib"],
                   "serial allocation probe one frame", "serial allocation probe one hundred frames",
                   single_unit=True, max_allocs=3, max_bytes=4097, rounds="100 frames")
        check_case(exe, ["packages/input", "input allocation probe", "--lib"],
                   "input allocation probe one frame", "input allocation probe one thousand frames",
                   single_unit=True, max_allocs=5, max_bytes=25504, rounds="1000 frames")
        check_case(exe, ["packages/audio", "audio allocation probe", "--lib"],
                   "audio allocation probe one block", "audio allocation probe one thousand blocks",
                   single_unit=True, max_allocs=24, max_bytes=5217, rounds="1000 blocks")


if __name__ == "__main__":
    check()
