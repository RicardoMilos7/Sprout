#!/usr/bin/env python3
"""Compare release frame processing with a fixed resident catalog and source poll oracle."""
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


def run(exe):
    groups = {0: [], 1: []}
    seen = set()
    for tag, mode, a, b in csv.reader(subprocess.check_output([str(exe.resolve())], text=True).splitlines()):
        mode, a, b = int(mode), int(a), int(b)
        if tag == 'verified' and mode not in seen and a == 512 and b == 512 + mode * 69 * 32:
            seen.add(mode)
        elif tag == 'sample' and mode in seen and a == len(groups[mode]) and b > 0:
            groups[mode].append(b)
        else:
            raise ValueError(f'bad fixture receipt: {tag}, {mode}, {a}, {b}')
    if seen != {0, 1} or any(len(ns) != 61 for ns in groups.values()):
        raise ValueError('incomplete samples')
    return groups


def q(values, p):
    return sorted(values)[math.ceil(len(values) * p / 100) - 1]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ('before', 'after'):
        ap.add_argument(f'--{k}', type=Path, required=True)
        ap.add_argument(f'--{k}-rev', required=True)
    ap.add_argument('--pairs', type=int, default=8)
    ap.add_argument('--cpu', type=int)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    if a.pairs < 2 or a.pairs % 2:
        ap.error('pairs must be even and at least 2')
    if a.cpu is not None:
        os.sched_setaffinity(0, {a.cpu})
    raw = {'before': [], 'after': []}
    for i in range(a.pairs):
        for k in (('before', 'after') if i % 2 == 0 else ('after', 'before')):
            raw[k].append(run(getattr(a, k)))
    summary = {}
    for mode in (0, 1):
        summary[mode] = {k: {f'p{p}_ns': q([x for r in runs for x in r[mode]], p) for p in (50,99)} for k,runs in raw.items()}
        ratios = [q(x[mode],50)/q(y[mode],50) for x,y in zip(raw['after'],raw['before'])]
        summary[mode].update(paired_p50_ratio=statistics.median(ratios), faster_pairs=sum(x<1 for x in ratios))
    root = Path(__file__).resolve().parents[3]
    result = {'schema':1, 'host':{'system':platform.system(),'kernel':platform.release(),'arch':platform.machine(),'pin_cpu':a.cpu},
              'carrot_pin':json.loads((root/'toolchain/carrot.json').read_text())['commit'],
              'workload_sha256':hashlib.sha256((root/'packages/asset_stream/bench/resident_queue/src/main.ct').read_bytes()).hexdigest(),
              'source_revisions':{k:getattr(a,k+'_rev') for k in raw},
              'binary_sha256':{k:hashlib.sha256(getattr(a,k).read_bytes()).hexdigest() for k in raw},
              'workload':{'resident_assets':512,'pending_reads':[0,1],'ticks_per_batch':32,'warmup_batches':8,'samples_per_process':61,'process_pairs':a.pairs},
              'summary':summary,'raw_ns':raw}
    a.out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
