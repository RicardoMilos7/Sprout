#!/usr/bin/env python3
"""Paired native release local-route timing; all routes must match exact baseline geometry."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess

EXPECTED = ['verified', '274', '3784780866599298262']


def run(exe):
    rows = list(csv.reader(subprocess.check_output([str(exe.resolve())], text=True).splitlines()))
    if not rows or rows[0] != EXPECTED or len(rows) != 62:
        raise ValueError('route oracle or sample count changed')
    times = []
    for i, (tag, index, ns) in enumerate(rows[1:]):
        if tag != 'sample' or int(index) != i or int(ns) <= 0:
            raise ValueError('invalid timing row')
        times.append(int(ns))
    return times


def pct(values, p):
    return sorted(values)[math.ceil(len(values) * p / 100) - 1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ('before', 'after'):
        parser.add_argument(f'--{k}', type=Path, required=True)
        parser.add_argument(f'--{k}-rev', required=True)
    parser.add_argument('--pairs', type=int, default=6)
    parser.add_argument('--cpu', type=int)
    parser.add_argument('--out', type=Path, required=True)
    a = parser.parse_args()
    if a.pairs < 2 or a.pairs % 2:
        parser.error('pairs must be even and at least 2')
    if a.cpu is not None:
        os.sched_setaffinity(0, {a.cpu})
    raw = {'before': [], 'after': []}
    for i in range(a.pairs):
        for k in (('before', 'after') if i % 2 == 0 else ('after', 'before')):
            raw[k].append(run(getattr(a, k)))
    summary = {k: {f'p{p}_ns': pct([x for r in runs for x in r], p) for p in (50, 99)} for k, runs in raw.items()}
    pair_ratios = [pct(x, 50)/pct(y, 50) for x,y in zip(raw['after'], raw['before'])]
    summary['paired_p50_ratio'] = statistics.median(pair_ratios)
    summary['faster_pairs'] = sum(x < 1 for x in pair_ratios)
    root = Path(__file__).resolve().parents[3]
    result = {'schema': 1, 'host': {'system': platform.system(), 'kernel': platform.release(), 'arch': platform.machine(), 'cpu_affinity': a.cpu},
              'carrot_pin': json.loads((root/'toolchain/carrot.json').read_text())['commit'],
              'source_revisions': {k: getattr(a, k+'_rev') for k in raw},
              'binary_sha256': {k: hashlib.sha256(getattr(a, k).read_bytes()).hexdigest() for k in raw},
              'workload': {'queries_per_batch':256, 'polygons':274, 'warmup_batches':8, 'samples_per_process':61, 'process_pairs':a.pairs, 'oracle':EXPECTED[-1]},
              'summary': summary, 'raw_ns': raw}
    a.out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
