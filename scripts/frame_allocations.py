"""Require zero extra allocations/bytes for 10,000 frames over identical setup."""
import json
import os
import subprocess

from toolchain import ROOT, compiler


def check():
    exe, _ = compiler()
    # BLOCKED(carrot#2120): the workspace -p path ignores --test selection.
    cmd = [exe, "test", "packages/core", "--test", "frame_churn", "--release",
           "--locked", "--format", "json", "--metrics"]
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                            env=dict(os.environ, CARROT_NO_VERDICT_CACHE="1"))
    if result.returncode:
        raise SystemExit(result.stderr + result.stdout)
    rows = {}
    for line in result.stdout.splitlines():
        event = json.loads(line)
        if event["event"] == "test_passed" and not event.get("cached", False):
            rows[event["name"]] = event["metrics"]
    if set(rows) != {"reserved only", "reserved plus ten thousand frames"}:
        raise SystemExit("missing fresh metrics: " + result.stdout)
    for key in ("heap_allocs", "heap_bytes"):
        before = rows["reserved only"][key]
        after = rows["reserved plus ten thousand frames"][key]
        if not isinstance(before, int) or before <= 0 or before != after:
            raise SystemExit(f"{key}: setup={before}, setup+10k={after}; expected equal positive counters")
        print(f"{key}: setup={before}, setup+10k={after}, extra=0")


if __name__ == "__main__":
    check()
