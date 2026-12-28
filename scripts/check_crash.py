"""Crash a running game and check that Studio stays open with its unsaved scene and code."""
import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from toolchain import ROOT, compiler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler")
    parser.add_argument("--studio", type=Path, help="a built Studio, instead of building one")
    args = parser.parse_args()
    # Changes that are not saved are kept for recovery beside the project, so use a copy.
    with tempfile.TemporaryDirectory(prefix="sprout-crash-", ignore_cleanup_errors=True) as tmp:
        studio = args.studio
        if studio is None:
            exe, _ = compiler(args.compiler)
            studio = Path(tmp) / ("studio.exe" if os.name == "nt" else "studio")
            subprocess.run([exe, "build", "editor/desktop", "--locked", "-o", str(studio)], check=True, cwd=ROOT)
        project = Path(tmp) / "garden"
        shutil.copytree(ROOT / "editor/demo", project, ignore=shutil.ignore_patterns(".sprout"))
        (project / "note.ct").write_text("saved\n", encoding="utf-8")
        subprocess.run([str(studio.resolve()), "--project", str(project), "--crash-smoke"], check=True, timeout=120)


if __name__ == "__main__":
    main()
