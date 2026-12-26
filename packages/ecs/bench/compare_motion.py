#!/usr/bin/env python3
"""Run alternating pairs of identical move_100k release binaries and its plain control."""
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


def run(exe):
    out = subprocess.check_output([str(exe.resolve())], text=True).splitlines()
    if not out or out[0] != 'checksum 72298560':
        raise ValueError('bad independent position/velocity checksum')
    rows = list(csv.DictReader(out[1:]))
    if len(rows) != 201 or any(int(r['sample']) != i for i, r in enumerate(rows)):
        raise ValueError('missing or out-of-order frame samples')
    result = {k: [int(r[k]) for r in rows] for k in ('ecs_ns', 'plain_ns')}
    if any(v <= 0 for s in result.values() for v in s):
        raise ValueError('invalid duration')
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ('before', 'after'):
        ap.add_argument(f'--{k}', required=True, type=Path)
        ap.add_argument(f'--{k}-rev', required=True)
    ap.add_argument('--pairs', type=int, default=6)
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
    for mode in ('ecs_ns', 'plain_ns'):
        medians = {k: [quantile(r[mode], 50) for r in runs] for k, runs in raw.items()}
        by_build = {k: {f'p{p}_ns': quantile([x for r in runs for x in r[mode]], p) for p in (50, 99)} for k, runs in raw.items()}
        by_build['faster_pairs'] = sum(a < b for b, a in zip(medians['before'], medians['after']))
        by_build['paired_p50_ratio'] = statistics.median(a/b for b, a in zip(medians['before'], medians['after']))
        summary[mode] = by_build
    root = Path(__file__).resolve().parents[3]
    result = {'schema': 1, 'host': {'system': platform.system(), 'kernel': platform.release(), 'arch': platform.machine(), 'pin_cpu': a.cpu},
              'carrot_pin': json.loads((root/'toolchain/carrot.json').read_text())['commit'],
              'workload_sha256': hashlib.sha256((root/'packages/ecs/examples/move_100k.ct').read_bytes()).hexdigest(),
              'source_revisions': {k: getattr(a, k+'_rev') for k in raw},
              'binary_sha256': {k: hashlib.sha256(getattr(a, k).read_bytes()).hexdigest() for k in raw},
              'workload': {'entities': 100000, 'warmup_pairs': 24, 'measured_pairs': 201, 'process_pairs': a.pairs},
              'summary': summary, 'raw_ns': raw}
    a.out.write_text(json.dumps(result, separators=(',', ':')) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
