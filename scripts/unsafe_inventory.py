"""List unsafe blocks per tracked Carrot file, and require a local safety invariant."""
from __future__ import annotations

import bisect
import json
import re
import subprocess
import sys

from toolchain import ROOT

# Only code tokens participate. In particular do not count literal examples in
# comments or raw strings, but do count the code inside "{...}" interpolation.
RAW = re.compile(r'r(#*)"')
WORD = re.compile(r"\w+")
CHAR = re.compile(r"'(?:\\u\{[0-9A-Fa-f]+\}|\\x[0-9A-Fa-f]{2}|\\.|[^'\\\n])'")
SAFETY = re.compile(r"^\s*//\s*SAFETY:\s*\S", re.I)


def block_sites(text):
    sites = []

    def string(i):
        while i < len(text):
            if text[i] == "\\":
                end = re.match(r"\\u\{[0-9A-Fa-f]+\}", text[i:])
                i += len(end[0]) if end else 2
            elif text.startswith(("{{", "}}"), i):
                i += 2
            elif text[i] == "{":
                i = code(i + 1, True)
            elif text[i] == '"':
                return i + 1
            else:
                i += 1
        return i

    def code(i, interpolation=False):
        depth = 0
        pending = None
        while i < len(text):
            if text[i].isspace():
                i += 1
                continue
            if text.startswith("//", i):
                i = text.find("\n", i)
                if i < 0:
                    return len(text)
                continue
            if text.startswith("/*", i):
                end = text.find("*/", i + 2)
                i = len(text) if end < 0 else end + 2
                continue
            if text[i] == "{":
                if pending is not None:
                    sites.append((pending, i))
                depth += 1
                pending = None
                i += 1
                continue
            pending = None
            if text[i] == "}":
                if interpolation and depth == 0:
                    return i + 1
                depth -= 1
            raw = RAW.match(text, i)
            if raw:
                delim = '"' + raw[1]
                end = text.find(delim, raw.end())
                i = len(text) if end < 0 else end + len(delim)
                continue
            char = CHAR.match(text, i)
            if char:
                i = char.end()
                continue
            if text[i] == '"':
                i = string(i + 1)
                continue
            word = WORD.match(text, i)
            if word:
                pending = i if word[0] == "unsafe" else None
                i = word.end()
                continue
            i += 1
        return i

    code(0)
    return sites


def inspect(text):
    starts = [0] + [m.end() for m in re.finditer(r"\n", text)]
    lines = text.split("\n")
    errors = []
    sites = block_sites(text)
    for start, brace in sites:
        line = bisect.bisect_right(starts, start)
        open_line = bisect.bisect_right(starts, brace)
        before = line > 1 and SAFETY.match(lines[line - 2])
        after_open = text[brace + 1:starts[open_line] if open_line < len(starts) else len(text)]
        inside = SAFETY.match(after_open) or (
            not after_open.strip() and open_line < len(lines) and SAFETY.match(lines[open_line])
        )
        if not (before or inside):
            errors.append(line)
    return len(sites), errors


def main():
    root = ROOT
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.ct"],
        cwd=root,
    ).decode("utf-8").split("\0")
    counts = {}
    failed = False
    for name in sorted(set(filter(None, paths))):
        path = root / name
        if not path.is_file():
            continue
        counts[name], errors = inspect(path.read_text(encoding="utf-8"))
        for line in errors:
            print(f"{name}:{line}: put // SAFETY: <invariant> immediately before or inside this block",
                  file=sys.stderr)
            failed = True
    print(json.dumps({"modules": counts, "total": sum(counts.values())}, indent=2))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
