"""Run the same Sprout gates locally and on the native CI matrix."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from toolchain import ROOT, compiler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler")
    parser.add_argument("--profile", choices=["debug", "release"], default="debug")
    parser.add_argument("--sanitize", choices=["undefined", "address,undefined"])
    args = parser.parse_args()
    exe, receipt = compiler(args.compiler)
    print(receipt, flush=True)
    env = dict(os.environ, CARROT_BIN=exe, CARROT_NO_VERDICT_CACHE="1")

    def run(*cmd):
        print("+", *map(str, cmd), flush=True)
        subprocess.run(cmd, check=True, cwd=ROOT, env=env)

    release = ["--release"] if args.profile == "release" else []
    run(sys.executable, ROOT / "scripts/unsafe_inventory.py")
    run(exe, "fmt", "--workspace", "--check")
    run(exe, "check", ".", "--workspace", "--all-targets", "--locked", *release)
    graph = json.loads(subprocess.check_output([exe, "metadata", ".", "--no-deps"], env=env, cwd=ROOT))
    if not graph["workspace_members"]:
        raise SystemExit("refusing to report green for an empty workspace")
    for package in graph["packages"]:
        if package["name"] in graph["workspace_members"]:
            run(exe, "lint", Path(package["manifest_path"]).parent, "--deny-warnings")
    sanitizer = ["--sanitize", args.sanitize] if args.sanitize else []
    run(exe, "test", ".", "--workspace", "--locked", *release, *sanitizer)
    if args.profile == "release" and not args.sanitize:
        # A named integration suite cannot silently turn green due to a typo in
        # a substring filter, and does not constrain future unrelated core APIs.
        # BLOCKED(carrot#2120): -p at a virtual root ignores --test selection.
        run(exe, "test", "packages/core", "--test", "fixed_clock_alloc",
            "--locked", "--release", "--max-heap-allocs", "0")
        run(sys.executable, ROOT / "scripts/frame_allocations.py")
    # A downstream-style example catches regressions in public imports and linking.
    command = [exe, "run", "packages/core", "--example", "fixed_clock", "--locked", *release]
    actual = subprocess.check_output(command, cwd=ROOT, env=env, text=True).strip()
    if actual != "ticks 3; dropped 2; remainder 3000000 ns":
        raise SystemExit(f"unexpected fixed_clock result: {actual!r}")
    print(actual)
    demo = subprocess.check_output([exe, "run", "games/math-demo", "--locked", *release],
                                   cwd=ROOT, env=env, text=True).strip().splitlines()
    if demo != ["2D: (12, 7)", "3D: (3, 5, 1)"]:
        raise SystemExit(f"unexpected transform demo: {demo!r}")
    playback = subprocess.check_output([exe, "run", "games/replay", "--locked", *release],
                                       cwd=ROOT, env=env, text=True).strip()
    if playback != "replay matched: fixed=8, updates=5, enter=2, exit=2, x=3, rng=1235366943":
        raise SystemExit(f"unexpected headless replay: {playback!r}")
    if args.profile == "release" and not args.sanitize:
        run(exe, "test", "games/math-demo", "--lib", "--locked", "--release", "--max-heap-allocs", "0")


if __name__ == "__main__":
    main()
