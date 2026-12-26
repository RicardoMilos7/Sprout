#!/usr/bin/env python3
"""Print the verified, pre-planner world.ct from public history; no file writes."""
import hashlib
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = '5832171588620e8fa34c80e89eb4c68d9a096923'
FILE = 'packages/ecs/src/world.ct'
EXPECTED_BASE = '75c9253c70dd889f5c9ff9ca68663b2f4b67f4ceca55072176dff0a3ae1ed417'
EXPECTED_FINAL = '8365124b81275115401ea68cb696f18dc81e04b26275242eb90c72c3e82fbfd4'
EXPECTED_REPLAY = '15e3483b64648f71eb47a4ac8ca3aed63aaa07b6dab55c055db7dacba2fcb97e'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source(rev):
    return subprocess.check_output(['git', 'show', f'{rev}:{FILE}'], cwd=ROOT)


def span(src):
    marker = b'    priv fn filtered_ref<'
    if src.count(marker) != 1:
        raise SystemExit('unexpected method boundary')
    begin = src.index(marker)
    end = src.index(b'\n    }\n', begin) + len(b'\n    }\n')
    return begin, end


def main():
    if len(sys.argv) != 2:
        raise SystemExit('usage: replay_ordered_baseline.py <first public commit containing run_from<T>>')
    base, final = source(BASE), source(sys.argv[1])
    if digest(base) != EXPECTED_BASE or digest(final) != EXPECTED_FINAL:
        raise SystemExit('refusing to synthesize an unknown source revision')
    a, b = span(base)
    c, d = span(final)
    original = final[:c] + base[a:b] + final[d:]
    if digest(original) != EXPECTED_REPLAY:
        raise SystemExit('replay did not produce the exact measured source')
    sys.stdout.buffer.write(original)


if __name__ == '__main__':
    main()
