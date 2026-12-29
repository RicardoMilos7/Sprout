"""Small helpers shared by the development, CI and benchmark commands."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PIN = json.loads((ROOT / "toolchain/carrot.json").read_text(encoding="utf-8"))


def compiler(command=None):
    """Refuse a different source receipt even if its semantic version matches."""
    exe = shutil.which(command or os.environ.get("CARROT_BIN") or "carrot")
    if not exe:
        raise SystemExit("Carrot not found. See docs/development.md or set CARROT_BIN.")
    exe = str(Path(exe).resolve())
    result = subprocess.check_output([exe, "--version"], text=True).strip()
    header, *lines = result.splitlines()
    info = dict(line.split(": ", 1) for line in lines if ": " in line)
    rev = info.get("commit", "")
    # Carrot's own development builds name the same commit in their version.
    names = ("carrot " + PIN["version"], f"carrot {PIN['version']}-dev.{rev}")
    if (header not in names
            or not re.fullmatch(r"[a-f0-9]{12,40}", rev)
            or not PIN["commit"].startswith(rev)
            or not info.get("llvm", "").startswith(PIN["llvm_series"] + ".")):
        raise SystemExit("Wrong Carrot compiler. See toolchain/carrot.json. Got:\n" + result)
    return exe, result
