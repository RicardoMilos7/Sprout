#!/usr/bin/env python3
"""Compare ordered vs packed cohort iteration before and after the planner change."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess

from compare_churn import quantile

STRIDES = (1000, 10, 1)
N = 100_000
SAMPLES = 101


def run(exe):
    groups = {s: {'table': [], 'packed': []} for s in STRIDES}
    checked = set()
    for row in csv.reader(subprocess.check_output([str(exe.resolve())], text=True).splitlines()):
        tag, stride, index, left, *right = row
        s, index, left = int(stride), int(index), int(left)
        nitems = (N + s - 1) // s
        if tag == 'verified' and not right and index == nitems and left == N*(N-1)//2 + 226*nitems and s not in checked:
            checked.add(s)
        elif tag == 'sample' and len(right) == 1 and s in checked and index == len(groups[s]['table']) and min(left, int(right[0])) > 0:
            groups[s]['table'].append(left)
            groups[s]['packed'].append(int(right[0]))
        else:
            raise ValueError(f'invalid oracle/sample: {row}')
    if checked != set(STRIDES) or any(len(m['table']) != SAMPLES for m in groups.values()):
        raise ValueError('incomplete oracle/samples')
    return groups


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ('before', 'after'):
        ap.add_argument(f'--{k}', required=True, type=Path)
        ap.add_argument(f'--{k}-rev', required=True)
    ap.add_argument('--pairs', type=int, default=4)
    ap.add_argument('--cpu', type=int)
    ap.add_argument('--out', required=True, type=Path)
    a = ap.parse_args()
    if a.pairs < 2 or a.pairs % 2:
        ap.error('--pairs must be even and at least 2')
    if a.cpu is not None:
        os.sched_setaffinity(0, {a.cpu})
    raw = {'before': [], 'after': []}
    for i in range(a.pairs):
        for k in (('before', 'after') if i % 2 == 0 else ('after', 'before')):
            raw[k].append(run(getattr(a, k)))
    summary = {}
    for s in STRIDES:
        by_build = {}
        for k, runs in raw.items():
            by_build[k] = {m: {f'p{p}_ns': quantile([x for r in runs for x in r[s][m]], p) for p in (50, 99)} for m in ('table', 'packed')}
        before = [quantile(r[s]['table'], 50) for r in raw['before']]
        after = [quantile(r[s]['table'], 50) for r in raw['after']]
        by_build['ordered_faster_pairs'] = sum(y < x for x, y in zip(before, after))
        by_build['ordered_paired_p50_ratio'] = statistics.median(y/x for x,y in zip(before, after))
        summary[N//s] = by_build
    root = Path(__file__).resolve().parents[3]
    result = {'schema': 1, 'host': {'system': platform.system(), 'kernel': platform.release(), 'arch': platform.machine(), 'pin_cpu': a.cpu},
              'carrot_pin': json.loads((root/'toolchain/carrot.json').read_text())['commit'],
              'workload_sha256': hashlib.sha256((root/'packages/ecs/examples/sparse_selection.ct').read_bytes()).hexdigest(),
              'source_revisions': {k: getattr(a, k+'_rev') for k in raw},
              'binary_sha256': {k: hashlib.sha256(getattr(a, k).read_bytes()).hexdigest() for k in raw},
              'workload': {'entities': N, 'selected': [N//s for s in STRIDES], 'warmup_pairs': 12, 'samples_per_mode_per_process': SAMPLES, 'process_pairs': a.pairs},
              'summary_by_selected': summary, 'raw_ns_by_stride': raw}
    a.out.write_text(json.dumps(result, separators=(',', ':')) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
