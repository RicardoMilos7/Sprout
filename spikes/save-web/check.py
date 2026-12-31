#!/usr/bin/env python3
"""Run Sprout save/load in independent wasm32-browser worlds against real localStorage."""
from argparse import ArgumentParser
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--carrot", default=os.environ.get("CARROT_BIN") or "carrot")
    p.add_argument("--packages", type=Path, default=os.environ.get("CARROT_PACKAGES"),
                   help="official Carrot packages directory, or set CARROT_PACKAGES")
    p.add_argument("--release", action="store_true", help="build the Release compiler profile")
    p.add_argument("--chromium", default=os.environ.get("CHROMIUM"))
    p.add_argument("--isolated-container", action="store_true", help="disposable local test environment only")
    args = p.parse_args()
    if not args.packages or not args.chromium:
        p.error("--packages and --chromium, or the corresponding environment variables, are required")
    adapter = args.packages / "javascript/browser/interop.mjs"
    browser_check = runpy.run_path(str(ROOT / "spikes/platforms/web/check.py"))["browser_check"]
    with tempfile.TemporaryDirectory(prefix="sprout-browser-saves-") as temp:
        root = Path(temp)
        site = root / "www"
        site.mkdir()
        subprocess.run([args.carrot, "build", str(HERE), "--locked", "--offline", "--target", "wasm32-browser",
                        "-j1", *(["--release"] if args.release else []), "-o", str(site / "saves.wasm")], check=True)
        shutil.copyfile(adapter, site / "interop.mjs")
        shutil.copyfile(adapter.with_name("bulk.mjs"), site / "bulk.mjs")
        shutil.copyfile(ROOT / "packages/game/browser/save-slots.mjs", site / "save-slots.mjs")
        browser_check(site, args.chromium, args.isolated_container, root, verifier=HERE / "verify.mjs", need_gpu=False)

if __name__ == "__main__":
    main()
