"""Fail if the hot inline scheduler adds heap requests or bytes over 999 frames."""
import json
import os
import subprocess
from pathlib import Path


PACKAGE = Path(__file__).resolve().parents[1]
command = [os.environ.get("CARROT", "carrot"), "test", ".", "--test", "frame_cost",
           "inline setup", "--release", "--locked", "--metrics", "--format", "json"]
# BLOCKED(carrot#2126): multi-unit package builds can emit null counters.
env = dict(os.environ, CARROT_CODEGEN_UNITS="1", CARROT_DIRECT_ARCHIVES="0",
           CARROT_NO_VERDICT_CACHE="1")
run = subprocess.run(command, cwd=PACKAGE, env=env, text=True, capture_output=True)
if run.returncode:
    raise SystemExit(run.stdout + run.stderr)
rows = {}
for line in run.stdout.splitlines():
    event = json.loads(line)
    if event["event"] == "test_passed" and not event.get("cached", False):
        rows[event["name"]] = event["metrics"]
one, many = "inline setup and one frame", "inline setup and one thousand frames"
if set(rows) != {one, many}:
    raise SystemExit("expected two fresh scheduler measurements: " + run.stdout)
for metric in ("heap_allocs", "heap_bytes"):
    a, b = rows[one].get(metric), rows[many].get(metric)
    if not isinstance(a, int) or a <= 0 or a != b:
        raise SystemExit(f"{metric}: 1 frame={a}, 1000 frames={b}; expected equal positive counters")
    print(f"{metric}: 1 frame={a}, 1000 frames={b}, extra=0")
