#!/usr/bin/env python3
"""Paired world-streaming bookkeeping benchmark, frozen handoff sequence oracle."""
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

EXPECTED = {0:(0,0,0,2197,13762957464662750405),1:(143529,8568,8536,539,15464946852920795799)}


def run(exe):
    groups={v:[] for v in EXPECTED}
    seen=set()
    for tag,variant,*fields in csv.reader(subprocess.check_output([str(exe.resolve())],text=True).splitlines()):
        mode=int(variant)
        values=tuple(map(int,fields))
        if tag=='verified' and mode not in seen and values==EXPECTED[mode]:
            seen.add(mode)
        elif tag=='sample' and mode in seen and len(values)==2 and values[0]==len(groups[mode]) and values[1]>0:
            groups[mode].append(values[1])
        else:
            raise ValueError(f'world receipt changed: {tag}, {mode}, {values}')
    if seen!=set(EXPECTED) or any(len(ns)!=41 for ns in groups.values()):
        raise ValueError('incomplete samples')
    return groups


def pct(values,p):
    return sorted(values)[math.ceil(len(values)*p/100)-1]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('before','after'):
        ap.add_argument(f'--{k}',type=Path,required=True)
        ap.add_argument(f'--{k}-rev',required=True)
    ap.add_argument('--pairs',type=int,default=6)
    ap.add_argument('--cpu',type=int)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    if a.pairs<2 or a.pairs%2:
        ap.error('pairs must be even and at least 2')
    if a.cpu is not None:
        os.sched_setaffinity(0,{a.cpu})
    raw={'before':[],'after':[]}
    for i in range(a.pairs):
        for k in (('before','after') if i%2==0 else ('after','before')):
            raw[k].append(run(getattr(a,k)))
    summary={}
    for mode in EXPECTED:
        summary[mode]={k:{f'p{p}_ns':pct([x for r in runs for x in r[mode]],p) for p in (50,99)} for k,runs in raw.items()}
        ratios=[pct(x[mode],50)/pct(y[mode],50) for x,y in zip(raw['after'],raw['before'])]
        summary[mode].update(paired_p50_ratio=statistics.median(ratios),faster_pairs=sum(x<1 for x in ratios))
    root=Path(__file__).resolve().parents[3]
    result={'schema':1,'host':{'system':platform.system(),'kernel':platform.release(),'arch':platform.machine(),'pin_cpu':a.cpu},
            'carrot_pin':json.loads((root/'toolchain/carrot.json').read_text())['commit'],
            'source_revisions':{k:getattr(a,k+'_rev') for k in raw},
            'workload_sha256':hashlib.sha256((root/'packages/streaming/bench/world_traverse/src/main.ct').read_bytes()).hexdigest(),
            'binary_sha256':{k:hashlib.sha256(getattr(a,k).read_bytes()).hexdigest() for k in raw},
            'workload':{'ticks_per_batch':32,'warmup_batches':8,'samples_per_process':41,'process_pairs':a.pairs,'oracle':EXPECTED},
            'summary':summary,'raw_ns':raw}
    a.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    main()
