"""Run the actual Studio and its child, requiring their completion receipts.

Use --suite all on a desktop with a working display and wgpu provider to also
present the editor and game windows. By default only the crash smoke runs.
"""
import argparse
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from toolchain import ROOT, compiler


# A user/window-manager Quit can also return success. Only the smoke's final
# receipt proves the requested frame sequence or the editor state survived.
RECEIPTS = {
    "--crash-smoke": r"Four crashes of the game left Studio open, with its unsaved scene and code\.",
    "--play-smoke": (r"Studio played [1-9]\d* objects in process [1-9]\d*, paused, stepped one "
                     r"frame, resumed, restarted and stopped it; the edit scene is unchanged\."),
    "--window-smoke": r"Native 2D, 3D and code window frames presented\.",
    "--game-smoke": r"The game window showed [1-9]\d* game frames at \d+ fps \([\d.]+ ms\) and closed\.",
}


def require_receipt(mode, output):
    if not any(re.fullmatch(RECEIPTS[mode], line.strip()) for line in output.splitlines()):
        raise RuntimeError(f"{mode} exited without its completion receipt")


def run_mode(studio, mode, root, env):
    # Fresh state for each smoke; the crash test deliberately changes a file.
    project = root / mode[2:]
    shutil.copytree(ROOT / "editor/demo", project, ignore=shutil.ignore_patterns(".sprout"))
    if mode == "--crash-smoke":
        (project / "note.ct").write_text("saved\n", encoding="utf-8")
    print(f"Starting {mode}", flush=True)
    process = subprocess.run([str(studio.resolve()), "--project", str(project), mode],
                             env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             encoding="utf-8", errors="replace", timeout=120)
    print(process.stdout, end="", flush=True)
    process.check_returncode()
    require_receipt(mode, process.stdout)


def modes_for(suite):
    if suite == "crash":
        return ("--crash-smoke",)
    if suite == "windows":
        return tuple(mode for mode in RECEIPTS if mode != "--crash-smoke")
    return tuple(RECEIPTS)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler")
    parser.add_argument("--studio", type=Path, help="test an existing Studio instead of building it")
    parser.add_argument("--suite", choices=("crash", "windows", "all"), default="crash",
                        help="crash isolation, Play plus native editor/game windows, or both")
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="sprout-studio-test-", ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        studio = args.studio
        if studio is None:
            exe, _ = compiler(args.compiler)
            studio = root / ("studio.exe" if os.name == "nt" else "studio")
            subprocess.run([exe, "build", "editor/desktop", "--locked", "-o", str(studio)], check=True, cwd=ROOT)
        env = os.environ.copy()
        for mode in modes_for(args.suite):
            run_mode(studio, mode, root, env)


if __name__ == "__main__":
    main()
