#!/usr/bin/env python3
"""Compare newline-delimited sprout_game.StateTrace records without loading two runs."""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path
import sys

MAX_LINE = 16 * 1024 * 1024


def records(stream, label):
    previous_tick = -1
    line_number = 0
    while raw := stream.readline(MAX_LINE + 1):
        line_number += 1
        if len(raw) > MAX_LINE:
            raise ValueError(f"{label}:{line_number}: trace record exceeds 16 MiB")
        try:
            row = json.loads(raw)
            tick = row["tick"]
            if type(tick) is not int or not previous_tick < tick < 1 << 64:
                raise ValueError("ticks must be strictly increasing unsigned 64-bit integers")
            previous_tick = tick
            rows = {}
            if not isinstance(row["fields"], list):
                raise ValueError("fields must be an array")
            for field in row["fields"]:
                name, entity, key, value = (field[n] for n in ("component", "entity", "field", "value"))
                if not all(isinstance(s, str) for s in (name, key, value)) or not name:
                    raise ValueError("fields must have a nonempty component, a field and text value")
                if type(entity) is not int or not 0 <= entity < 1 << 64:
                    raise ValueError("invalid entity id")
                identity = (name, entity, key)
                if identity in rows:
                    raise ValueError(f"duplicate key: {identity!r}")
                rows[identity] = value
            digest = row["digest"]
            if type(digest) is not int or not 0 <= digest < 1 << 64:
                raise ValueError("invalid tick digest")
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"{label}:{line_number}: {exc}") from exc
        yield tick, digest, rows


def compare(left, right):
    count = 0
    for a, b in itertools.zip_longest(records(left, "left"), records(right, "right")):
        if a is None:
            return 1, f"tick {b[0]} absent from left"
        if b is None:
            return 1, f"tick {a[0]} absent from right"
        if a[0] != b[0]:
            return 1, f"tick {min(a[0], b[0])} absent from {'left' if a[0] > b[0] else 'right'}"
        # Deliberately compare full fields even for matching 64-bit checksums.
        for key in sorted(a[2].keys() | b[2].keys()):
            if a[2].get(key) != b[2].get(key):
                component, entity, field = key
                val = lambda x: repr(x[2][key]) if key in x[2] else '<absent>'
                return 1, f"tick {a[0]}, entity {entity}, {component}.{field or '<present>'}: {val(a)} != {val(b)}"
        if a[1] != b[1]:
            return 1, f"tick {a[0]}: different digest despite identical fields (incompatible or damaged report)"
        count += 1
    if not count:
        raise ValueError("both traces are empty")
    return 0, f"{count} identical ticks"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    args = parser.parse_args()
    try:
        with args.left.open("rb") as a, args.right.open("rb") as b:
            status, message = compare(a, b)
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    print(message)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
