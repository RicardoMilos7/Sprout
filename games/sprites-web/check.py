#!/usr/bin/env python3
"""Build a locked Sprout wasm32-browser package and require real WebGPU output."""
from argparse import ArgumentParser
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--carrot", default=os.environ.get("CARROT_BIN") or "carrot")
    parser.add_argument("--chromium", default=os.environ.get("CHROMIUM"),
                        help="Chrome executable (or set CHROMIUM); a missing WebGPU adapter is a failure")
    parser.add_argument("--release", action="store_true")
    parser.add_argument("--isolated-container", action="store_true",
                        help="test only: disable sandbox in a disposable local-only container if necessary")
    args = parser.parse_args()
    if not args.chromium:
        parser.error("--chromium or CHROMIUM is required; this is not a compile-only smoke")
    browser_check = runpy.run_path(str(ROOT / "spikes/platforms/web/check.py"))["browser_check"]
    with tempfile.TemporaryDirectory(prefix="sprout-sprite-web-") as directory:
        tmp = Path(directory)
        site = tmp / "site"
        site.mkdir()
        subprocess.run([args.carrot, "build", str(HERE), "--locked", "--target", "wasm32-browser", "-j1",
                        *(["--release"] if args.release else []), "-o", str(site / "sprout.wasm")], check=True)
        browser_check(site, args.chromium, args.isolated_container, tmp,
                      verifier=HERE / "verify.mjs", need_gpu=True)


if __name__ == "__main__":
    main()
