"""Fail if the hot inline or native scheduler adds heap requests or bytes over 999 frames."""
import json
import os
import subprocess
from pathlib import Path


PACKAGE = Path(__file__).resolve().parents[1]
command = [os.environ.get("CARROT", "carrot"), "test", ".", "--test", "frame_cost",
           "--release", "--locked", "--metrics", "--format", "json"]
env = dict(os.environ, CARROT_NO_VERDICT_CACHE="1")
run = subprocess.run(command, cwd=PACKAGE, env=env, text=True, capture_output=True)
if run.returncode:
    raise SystemExit(run.stdout + run.stderr)
rows = {}
for line in run.stdout.splitlines():
    event = json.loads(line)
    if event["event"] == "test_passed" and not event.get("cached", False):
        rows[event["name"]] = event["metrics"]
modes = ("inline", "native")
expected = {f"{mode} setup and one {count}" for mode in modes for count in ("frame", "thousand frames")}
if set(rows) != expected:
    raise SystemExit("expected four fresh scheduler measurements: " + run.stdout)
for mode in modes:
    one, many = rows[f"{mode} setup and one frame"], rows[f"{mode} setup and one thousand frames"]
    for metric in ("heap_allocs", "heap_bytes"):
        a, b = one.get(metric), many.get(metric)
        if not isinstance(a, int) or a <= 0 or a != b:
            raise SystemExit(f"{mode} {metric}: 1 frame={a}, 1000 frames={b}; expected equal positive counters")
        print(f"{mode} {metric}: 1 frame={a}, 1000 frames={b}, extra=0")
