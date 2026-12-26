"""Require zero extra allocations/bytes for 10,000 frames over identical setup."""
import json
import os
import subprocess

from toolchain import ROOT, compiler


def check_case(exe, arguments, setup, hot, *, single_unit=False):
    cmd = [exe, "test", *arguments, "--release", "--locked", "--format", "json", "--metrics"]
    env = dict(os.environ, CARROT_NO_VERDICT_CACHE="1")
    if single_unit:
        # The pinned compiler omits allocator counters on some multi-unit test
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
            raise SystemExit(f"{hot}: {key}: setup={before}, setup+10k={after}; expected equal positive counters")
        print(f"{hot}: {key}: setup={before}, setup+10k={after}, extra=0")


def check():
    exe, _ = compiler()
    # BLOCKED(carrot#2120): the workspace -p path ignores --test selection.
    check_case(exe, ["packages/core", "--test", "frame_churn"],
               "reserved only", "reserved plus ten thousand frames")
    check_case(exe, ["games/replay", "replay hot loop", "--lib"],
               "replay hot loop setup", "replay hot loop setup plus ten thousand frames", single_unit=True)


if __name__ == "__main__":
    check()
