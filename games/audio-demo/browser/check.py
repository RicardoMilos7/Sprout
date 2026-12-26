#!/usr/bin/env python3
"""Build a distributable game-audio page or run its PCM oracle in real Chrome."""
from argparse import ArgumentParser
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--carrot", default=os.environ.get("CARROT_BIN") or os.environ.get("CARROT", "carrot"))
    parser.add_argument("--release", action="store_true")
    parser.add_argument("--out", type=Path, help="copy the four distributable files here")
    parser.add_argument("--chromium", help="real Chrome executable for the offline Web Audio oracle")
    parser.add_argument("--isolated-container", action="store_true",
                        help="test only: disable the Chrome sandbox for a disposable trusted container if required")
    args = parser.parse_args()
    if not (args.out or args.chromium) or (args.isolated_container and not args.chromium):
        parser.error("specify --out, --chromium, or both; --isolated-container requires --chromium")
    with tempfile.TemporaryDirectory(prefix="sprout-audio-web-") as directory:
        tmp = Path(directory)
        site = tmp / "site"
        site.mkdir()
        subprocess.run([args.carrot, "build", str(HERE), "--locked", "--target", "wasm32-browser",
                        *(["--release"] if args.release else []), "-o", str(site / "contact.wasm")], check=True)
        for f in ("index.html", "browser-host.mjs"):
            shutil.copyfile(HERE / f, site / f)
        if args.out:
            args.out.mkdir(parents=True, exist_ok=True)
            for f in ("index.html", "browser-host.mjs", "contact.mjs", "contact.wasm"):
                shutil.copyfile(site / f, args.out / f)
        if args.chromium:
            # Use the same bounded local-only result channel as the M0 platform
            # spike; deliberately do not request GPU or any extra browser flags.
            run = runpy.run_path(str(ROOT / "spikes/platforms/web/check.py"))["browser_check"]
            run(site, args.chromium, args.isolated_container, tmp,
                verifier=HERE / "verify.mjs", need_gpu=False)

if __name__ == "__main__":
    main()
