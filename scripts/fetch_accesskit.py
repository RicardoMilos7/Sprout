#!/usr/bin/env python3
"""Fetch AccessKit, through which Studio and exported games talk to screen readers.

  fetch_accesskit.py [FOLDER] [--archive FILE.zip]

The release and the checksums of its files are in toolchain/accesskit.json. The
library goes to .toolchain/accesskit, where Studio and `sprout export` find it,
or to FOLDER. Its full path is printed. Nothing from the archive is run.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "toolchain/accesskit.json"


def target():
    machine = platform.machine().lower()
    system = {"win32": "windows", "darwin": "macos"}.get(sys.platform, sys.platform)
    return f"{system}-{({'amd64': 'x86_64', 'arm64': 'aarch64'}).get(machine, machine)}"


def checked(data, digest, what):
    if hashlib.sha256(data).hexdigest() != digest:
        raise SystemExit(f"{what} does not have the pinned checksum")
    return data


def fetch(folder, archive=None, pin=None, where=None):
    pin = pin or json.loads(PIN.read_text(encoding="utf-8"))
    where = where or target()
    if where not in pin["libraries"]:
        raise SystemExit(f"AccessKit {pin['version']} has no library for {where}")
    row = pin["libraries"][where]
    path = Path(folder).resolve() / row["file"]
    if path.exists():
        checked(path.read_bytes(), row["sha256"], path)
        return path
    if archive:
        data = Path(archive).read_bytes()
    else:
        with urllib.request.urlopen(pin["url"], timeout=90) as answer:
            data = answer.read(pin["bytes"] + 1)
    with zipfile.ZipFile(io.BytesIO(checked(data, pin["sha256"], pin["url"]))) as z:
        library = checked(z.read(row["member"]), row["sha256"], row["member"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(library)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", nargs="?", default=ROOT / ".toolchain/accesskit", type=Path)
    parser.add_argument("--archive", type=Path, help="the release, already downloaded")
    a = parser.parse_args()
    print(fetch(a.folder, a.archive))
