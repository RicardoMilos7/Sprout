#!/usr/bin/env python3
"""Compare two release builds of the identical structural_churn.ct workload."""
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

VARIANTS = (1, 64)
N = 1024
SAMPLES = 61


def run(exe):
    groups = {v: [] for v in VARIANTS}
    checked = set()
    output = subprocess.check_output([str(exe.resolve())], text=True)
    for tag, variant, field, value in csv.reader(output.splitlines()):
        variant, field, value = int(variant), int(field), int(value)
        if tag == 'verified' and field == N and value == 3 * N * (N - 1) // 2 + 7 * N and variant not in checked:
            checked.add(variant)
        elif tag == 'sample' and variant in checked and field == len(groups[variant]) and value > 0:
            groups[variant].append(value)
        else:
            raise ValueError(f'invalid oracle/sample: {tag}, {variant}, {field}, {value}')
    if checked != set(VARIANTS) or any(len(ns) != SAMPLES for ns in groups.values()):
        raise ValueError('incomplete timing/oracle')
    return groups


def quantile(ns, p):
    return sorted(ns)[math.ceil(len(ns) * p / 100) - 1]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--before', required=True, type=Path)
    ap.add_argument('--after', required=True, type=Path)
    ap.add_argument('--before-rev', required=True)
    ap.add_argument('--after-rev', required=True)
    ap.add_argument('--pairs', type=int, default=6)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--cpu', type=int, help='optional single allowed Linux CPU')
    args = ap.parse_args()
    if args.pairs < 2 or args.pairs % 2:
        ap.error('--pairs must be even and at least 2 (balanced order)')
    if args.cpu is not None:
        os.sched_setaffinity(0, {args.cpu})
    raw = {'before': [], 'after': []}
    for i in range(args.pairs):
        for k in (('before', 'after') if i % 2 == 0 else ('after', 'before')):
            raw[k].append(run(getattr(args, k)))
    summary = {}
    for variant in VARIANTS:
        series = {k: [r[variant] for r in runs] for k, runs in raw.items()}
        p50 = {k: [quantile(r, 50) for r in s] for k, s in series.items()}
        summary[variant] = {k: {f'p{p}_ns': quantile([x for r in s for x in r], p) for p in (50, 99)}
                            for k, s in series.items()}
        summary[variant]['paired_median_ratio'] = statistics.median(a/b for a, b in zip(p50['after'], p50['before']))
        summary[variant]['faster_pairs'] = sum(a < b for a, b in zip(p50['after'], p50['before']))
    root = Path(__file__).resolve().parents[3]
    cpu = platform.processor() or platform.machine()
    if platform.system() == 'Linux':
        cpu = next((s.split(':', 1)[1].strip() for s in Path('/proc/cpuinfo').read_text().splitlines() if s.startswith('model name')), cpu)
    result = {'schema': 1, 'host': {'system': platform.system(), 'kernel': platform.release(), 'arch': platform.machine(), 'cpu': cpu, 'pin_cpu': args.cpu},
              'carrot_pin': json.loads((root / 'toolchain/carrot.json').read_text())['commit'],
              'workload_sha256': hashlib.sha256((root / 'packages/ecs/examples/structural_churn.ct').read_bytes()).hexdigest(),
              'source_revisions': {'before': args.before_rev, 'after': args.after_rev},
              'binary_sha256': {k: hashlib.sha256(getattr(args, k).read_bytes()).hexdigest() for k in raw},
              'workload': {'entities': N, 'dense_add_removes_per_interval': 2*N, 'warmup_intervals': 8, 'samples_per_process': SAMPLES, 'process_pairs': args.pairs},
              'summary': summary, 'raw_ns': raw}
    args.out.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
