#!/usr/bin/env python3
"""Measure genuine compiled Carrot ECS and control frames, retaining raw data."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import tempfile

PACKAGE=Path(__file__).resolve().parents[1]
ROOT=PACKAGE.parents[1]
SCENE="100000/3xf32/24warm/201alternating/v1"
def percentiles(ns):
    sorted_ns=sorted(ns)
    return {f"p{p}_ns":sorted_ns[math.ceil(len(ns)*p/100)-1] for p in (50,99)} | {"max_ns":max(ns)}
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--machine-id",required=True)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--baseline",type=Path)
    args=parser.parse_args()
    ct=os.environ.get("CARROT_BIN","carrot")
    with tempfile.TemporaryDirectory() as td:
        binary=Path(td)/("move_100k.exe" if os.name=="nt" else "move_100k")
        subprocess.run([ct,"build",str(PACKAGE),"--release","--example","move_100k","-o",str(binary)],check=True)
        data=subprocess.check_output([str(binary)],text=True).splitlines()
    if data[0]!="checksum 72298560": raise SystemExit("unexpected output checksum")
    rows=list(csv.DictReader(data[1:]))
    if len(rows)!=201 or [int(row["sample"]) for row in rows]!=list(range(201)):
        raise SystemExit("sample set incomplete")
    samples={name:[int(row[name+"_ns"]) for row in rows] for name in ("ecs","plain")}
    if not all(n>0 for values in samples.values() for n in values):raise SystemExit("invalid frame duration")
    cpu=platform.processor() or platform.machine()
    if platform.system()=="Linux":
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu=line.split(":",1)[1].strip()
                break
    metadata={"machine":args.machine_id,"system":platform.system(),"kernel":platform.release(),
              "arch":platform.machine(),"cpu":cpu,"scene":SCENE,
              "compiler":subprocess.check_output([ct,"--version"],text=True).strip(),
              "pin":json.loads((ROOT/"toolchain/carrot.json").read_text())["commit"]}
    summary={name:percentiles(ns) for name,ns in samples.items()}
    result={"format":1,"metadata":metadata,"summary":summary,"raw_ns":samples,"checksum":72298560,
            "workload_source_sha256":hashlib.sha256((PACKAGE/"examples/move_100k.ct").read_bytes()).hexdigest()}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(summary))
    if args.baseline:
        old=json.loads(args.baseline.read_text())
        if old.get("metadata")!=metadata or old.get("workload_source_sha256")!=result["workload_source_sha256"]:
            raise SystemExit("refusing comparison of unlike machines, compilers or workloads")
        for p in ("p50_ns","p99_ns"):
            if summary["ecs"][p]*10>old["summary"]["ecs"][p]*11:
                raise SystemExit(f"ECS {p} regressed more than 10%")
    if summary["ecs"]["p99_ns"]>=2_000_000:raise SystemExit("ECS p99 missed the 2 ms budget")
if __name__=="__main__":
    main()
