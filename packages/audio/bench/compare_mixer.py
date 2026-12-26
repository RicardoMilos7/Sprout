#!/usr/bin/env python3
"""Paired native release mixer or acoustic coefficient benchmarks with frozen oracles."""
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

FIXTURES = {'mixer': {0:(101376,524288),4:(101376,523776),128:(101376,507904)},
            'reverb': {1:(1,13009649751233493383),128:(128,10317738447081612855)}}


def run(exe, expected):
    groups = {v: [] for v in expected}
    seen = set()
    for tag, variant, field, value in csv.reader(subprocess.check_output([str(exe.resolve())], text=True).splitlines()):
        variant,field,value = int(variant),int(field),int(value)
        if tag == 'verified' and variant not in seen and (field,value) == expected[variant]:
            seen.add(variant)
        elif tag == 'sample' and variant in seen and field == len(groups[variant]) and value > 0:
            groups[variant].append(value)
        else:
            raise ValueError(f'bad fixture receipt: {tag}, {variant}, {field}, {value}')
    if seen != set(expected) or any(len(ns) != 41 for ns in groups.values()):
        raise ValueError('incomplete samples')
    return groups


def pct(values, p):
    return sorted(values)[math.ceil(len(values)*p/100)-1]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--fixture', choices=FIXTURES, required=True)
    for k in ('before','after'):
        ap.add_argument(f'--{k}', type=Path, required=True)
        ap.add_argument(f'--{k}-rev', required=True)
    ap.add_argument('--pairs', type=int, default=8)
    ap.add_argument('--cpu', type=int)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    if a.pairs < 2 or a.pairs % 2:
        ap.error('pairs must be even and at least 2')
    if a.cpu is not None:
        os.sched_setaffinity(0,{a.cpu})
    raw = {'before':[], 'after':[]}
    expected = FIXTURES[a.fixture]
    for i in range(a.pairs):
        for k in (('before','after') if i%2==0 else ('after','before')):
            raw[k].append(run(getattr(a,k),expected))
    summary = {}
    for variant in expected:
        summary[variant] = {k:{f'p{p}_ns':pct([x for r in runs for x in r[variant]],p) for p in (50,99)} for k,runs in raw.items()}
        ratios = [pct(x[variant],50)/pct(y[variant],50) for x,y in zip(raw['after'],raw['before'])]
        summary[variant].update(paired_p50_ratio=statistics.median(ratios),faster_pairs=sum(x<1 for x in ratios))
    root = Path(__file__).resolve().parents[3]
    workload = root / ('packages/audio/bench/active_mixer/src/main.ct' if a.fixture=='mixer' else 'packages/acoustics/bench/reverb_tiers/src/main.ct')
    result={'schema':1,'host':{'system':platform.system(),'kernel':platform.release(),'arch':platform.machine(),'pin_cpu':a.cpu},
            'carrot_pin':json.loads((root/'toolchain/carrot.json').read_text())['commit'],
            'fixture':a.fixture,'oracle':expected,'workload_sha256':hashlib.sha256(workload.read_bytes()).hexdigest(),
            'source_revisions':{k:getattr(a,k+'_rev') for k in raw},
            'binary_sha256':{k:hashlib.sha256(getattr(a,k).read_bytes()).hexdigest() for k in raw},
            'workload':{'warmup_batches':8,'samples_per_process':41,'process_pairs':a.pairs,'variants':list(expected)},
            'summary':summary,'raw_ns':raw}
    a.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    main()
