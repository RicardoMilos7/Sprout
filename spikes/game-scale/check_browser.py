#!/usr/bin/env python3
"""Verify the example's real no-thread fallback in an isolated browser origin."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
BROWSER = HERE.parent / "platforms/web/check.py"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", required=True)
    parser.add_argument("--carrot", default=os.environ.get("CARROT_BIN") or "carrot")
    parser.add_argument("--isolated-container", action="store_true",
                        help="disposable test containers that cannot nest Chromium's sandbox only")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="sprout-browser-rows-") as temp:
        root = Path(temp)
        site = root / "site"
        site.mkdir()
        subprocess.run([args.carrot, "build", str(HERE / "browser"), "--locked", "--offline",
                        "--target", "wasm32-browser", "-j1", "-o", str(site / "rows.wasm")], check=True)
        runpy.run_path(str(BROWSER))["browser_check"](site, args.chromium, args.isolated_container, root,
                                                       verifier=HERE / "verify-rows.mjs", need_gpu=False)


if __name__ == "__main__":
    main()
