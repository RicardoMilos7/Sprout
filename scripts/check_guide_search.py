#!/usr/bin/env python3
"""Exercise the same generated game API and search UI served by the release guide."""
import argparse
from pathlib import Path
import runpy
import subprocess
import tempfile

from game_guide import check_search
from toolchain import ROOT, compiler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", required=True, help="real Chrome/Chromium executable")
    parser.add_argument("--carrot", help="pinned Carrot compiler path")
    parser.add_argument("--isolated-container", action="store_true",
                        help="only for trusted disposable test containers without nested browser sandboxes")
    args = parser.parse_args()
    exe, _ = compiler(args.carrot)
    with tempfile.TemporaryDirectory(prefix="sprout-guide-search-") as directory:
        base = Path(directory)
        site = base/"site"
        site.mkdir()
        subprocess.run([exe, "doc", "packages/game", "-o", str(site/"api")], cwd=ROOT, check=True)
        print(f"Generated and checked {check_search(site/'api')} API entries", flush=True)
        browser_check = runpy.run_path(str(ROOT/"spikes/platforms/web/check.py"))["browser_check"]
        browser_check(site, args.chromium, args.isolated_container, base,
                      verifier=ROOT/"scripts/fixtures/guide-search.mjs", need_gpu=False)


if __name__ == "__main__":
    main()
