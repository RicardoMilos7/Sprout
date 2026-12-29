#!/usr/bin/env python3
"""Follow a page of the guide: write its files, run its commands, compare what they say.

A fence ```carrot PATH holds a whole file. ```sh holds commands, and ```text what the
last of them has to print, line by line in any place. A command with --watch does not
end by itself, so its page is only checked up to there.
"""
import argparse
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["firefly-night.md"]
ENGINE = "/path/to/Sprout"


def fences(text):
    return [(info.split(), body) for info, body in
            re.findall(r"^```([^\n`]+)\n(.*?)^```$", text.replace("\r\n", "\n"), re.M | re.S)]


def command(line, sprout):
    words = [str(ROOT) if w == ENGINE else w for w in shlex.split(line)]
    if words[:2] == ["sprout", "game"]:
        return [str(sprout), *words[1:]]
    if words[:2] == ["carrot", "test"]:
        return [os.environ.get("CARROT_BIN", "carrot"), *words[1:]]
    raise ValueError(f"the guide may only run sprout game and carrot test: {line}")


def follow(page, sprout, folder):
    game, said, counts = None, None, {"files": 0, "commands": 0, "lines": 0}
    for info, body in fences(page.read_text(encoding="utf-8")):
        if info[0] == "carrot" and len(info) == 2:
            path = PurePosixPath(info[1])
            if game is None or path.is_absolute() or ".." in path.parts:
                raise ValueError(f"{page.name}: {path} has no game to go to")
            (folder / game / path).write_text(body, encoding="utf-8", newline="\n")
            counts["files"] += 1
        elif info == ["sh"]:
            for line in body.splitlines():
                args = command(line, sprout)
                if "--watch" in args:
                    said = None
                    continue
                if args[1:3] == ["game", "new"]:
                    game = args[3]
                ran = subprocess.run(args, cwd=folder, capture_output=True, text=True, encoding="utf-8", timeout=300)
                said = ran.stdout + ran.stderr
                if ran.returncode:
                    raise RuntimeError(f"{page.name}: {line}\n{said[-3000:]}")
                counts["commands"] += 1
        elif info == ["text"]:
            if said is None:
                raise ValueError(f"{page.name}: nothing was run before {body!r}")
            for line in body.splitlines():
                if line not in said:
                    raise RuntimeError(f"{page.name}: expected {line}\n{said[-3000:]}")
                counts["lines"] += 1
        else:
            raise ValueError(f"{page.name}: a fence that is not checked: {info}")
    if not all(counts.values()):
        raise ValueError(f"{page.name}: too little to check: {counts}")
    return counts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sprout", type=Path)
    sprout = p.parse_args().sprout.resolve()
    for name in PAGES:
        with tempfile.TemporaryDirectory(prefix="sprout-guide-", ignore_cleanup_errors=True) as t:
            n = follow(ROOT / "docs/guide" / name, sprout, Path(t))
        print(f"{name}: wrote {n['files']} files, ran {n['commands']} commands and found all {n['lines']} lines")
