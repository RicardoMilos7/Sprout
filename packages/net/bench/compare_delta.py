#!/usr/bin/env python3
"""Paired offline replication timing, requiring exact original wire snapshots."""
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

EXPECTED = {32:(97,5368579855233568721),1024:(3517,10101978186276424398)}


def run(exe):
    groups = {v:[] for v in EXPECTED}
    seen=set()
    for tag,n,a,b in csv.reader(subprocess.check_output([str(exe.resolve())],text=True).splitlines()):
        n,a,b=int(n),int(a),int(b)
        if tag=='verified' and n not in seen and (a,b)==EXPECTED[n]:
            seen.add(n)
        elif tag=='sample' and n in seen and a==len(groups[n]) and b>0:
            groups[n].append(b)
        else:
            raise ValueError(f'bad wire receipt: {tag}, {n}, {a}, {b}')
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
    for n in EXPECTED:
        summary[n]={k:{f'p{p}_ns':pct([x for r in runs for x in r[n]],p) for p in (50,99)} for k,runs in raw.items()}
        ratios=[pct(x[n],50)/pct(y[n],50) for x,y in zip(raw['after'],raw['before'])]
        summary[n].update(paired_p50_ratio=statistics.median(ratios),faster_pairs=sum(x<1 for x in ratios))
    root=Path(__file__).resolve().parents[3]
    result={'schema':1,'host':{'system':platform.system(),'kernel':platform.release(),'arch':platform.machine(),'pin_cpu':a.cpu},
            'carrot_pin':json.loads((root/'toolchain/carrot.json').read_text())['commit'],
            'source_revisions':{k:getattr(a,k+'_rev') for k in raw},
            'workload_sha256':hashlib.sha256((root/'packages/net/bench/snapshot_delta/src/main.ct').read_bytes()).hexdigest(),
            'binary_sha256':{k:hashlib.sha256(getattr(a,k).read_bytes()).hexdigest() for k in raw},
            'workload':{'round_trips_per_batch':32,'warmup_batches':8,'samples_per_process':41,'process_pairs':a.pairs,'oracle':EXPECTED},
            'summary':summary,'raw_ns':raw}
    a.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    main()
