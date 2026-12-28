"""Run the native, seeded full-service headless crossing and preserve timings."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--gpu", action="store_true", help="include real offscreen renderer and synchronous readback")
    parser.add_argument("--compare-lod", action="store_true", help="interleave LOD and all-fine GPU runs on identical crossings")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--cpu", type=int, help="optional Linux logical CPU")
    parser.add_argument("--max-worst-ms", type=float, help="optional budget for a controlled reference machine")
    args = parser.parse_args()
    if not sys.platform.startswith("linux") or not 1 <= args.rounds <= 64:
        parser.error("Linux is required for per-child RSS; rounds must be in [1,64]")
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            parser.error("requested CPU is outside this process's affinity")
        os.sched_setaffinity(0, {args.cpu})
    executable = args.binary.resolve(strict=True)
    env = dict(os.environ, SPROUT_WORLD_FRAME_SAMPLES="1")
    runs = []
    receipt = dict(frames=2048, teleports=33, attached=1941, retired=1941,
                   peak_leases=12, peak_cells=108, ai_visits=5742,
                   silent_frames=198, digest=2693746476435094079)
    schedule = []
    for i in range(args.rounds):
        schedule.extend((["fine", "lod"] if i%2 == 0 else ["lod", "fine"]) if args.compare_lod else ["lod" if args.gpu else "services"])
    def pct(sample, q):
        return sorted(sample)[math.ceil(q*len(sample))-1]
    for mode in schedule:
        env.pop("SPROUT_WORLD_GPU_CROSSING", None)
        env.pop("SPROUT_WORLD_FINE_REFERENCE", None)
        if mode in {"fine", "lod"}: env["SPROUT_WORLD_GPU_CROSSING"] = "1"
        if mode == "fine": env["SPROUT_WORLD_FINE_REFERENCE"] = "1"
        with tempfile.TemporaryFile(mode="w+b") as output:
            child = subprocess.Popen([str(executable)], stdout=output, env=env)
            _, status, usage = os.wait4(child.pid, 0)
            child.returncode = os.waitstatus_to_exitcode(status)
            if child.returncode != 0:
                raise RuntimeError(f"native world runner returned {child.returncode}")
            output.seek(0)
            lines = output.read().decode().splitlines()
        ns = [int(x[9:]) for x in lines if x.startswith("frame_ns=")]
        markers = [x for x in lines if x.startswith("WORLD_SERVICES ")]
        if len(markers) != 1 or len(ns) != 2048 or any(t <= 0 for t in ns):
            raise ValueError("missing or malformed native samples")
        fields = {k: int(v) for k, v in (p.split("=") for p in markers[0].split()[1:])}
        if any(fields.get(k) != v for k, v in receipt.items()):
            raise ValueError(f"incorrect lifecycle receipt: {fields}")
        ordered = sorted(ns)
        quantitative = {key: ordered[math.ceil(q*len(ordered))-1] for key, q in
                        (("p50_ns",.5), ("p99_ns",.99), ("p999_ns",.999), ("worst_ns",1))}
        if any(fields.get(k) != v for k, v in quantitative.items()) or fields["missed_60hz"] != sum(n > 16_666_667 for n in ns):
            raise ValueError("native timings disagree with raw samples")
        extra = {}
        if mode != "services":
            draw = [x for x in lines if x.startswith("WORLD_RENDER ")]
            adapters = [x for x in lines if x.startswith("WORLD_RENDER_ADAPTER ")]
            if len(draw) != 1 or len(adapters) != 1: raise ValueError("renderer gate was not executed")
            counts = {k:int(v) for k,v in (p.split("=") for p in draw[0].split()[1:])}
            expected_coarse = 10843 if mode == "lod" else 0
            expected_fine = 16153 - expected_coarse
            if (counts["drawn"],counts["empty"],counts["fine_instances"],counts["coarse_instances"],counts["peak_instances"]) != (1856,192,expected_fine,expected_coarse,21):
                raise ValueError(f"incorrect real-draw receipt for {mode}: {counts}")
            if counts["submitted_triangles"] != expected_fine*512+expected_coarse*104: raise ValueError("bad triangle total")
            extra.update(render=counts,adapter=adapters[0],near_p50_ns=pct([n for i,n in enumerate(ns) if i//16%2==0], .5),
                         far_p50_ns=pct([n for i,n in enumerate(ns) if i//16%2==1], .5))
        runs.append(dict(mode=mode,frames_ns=ns, high_water_bytes=usage.ru_maxrss*1024,
                         **quantitative, missed_60hz=fields["missed_60hz"], **extra))
    scope = "streaming + Jolt step + nav/AI/voice lifecycle + offline PCM"
    scope += " + actual offscreen GPU draw and synchronized readback" if args.gpu or args.compare_lod else "; no render"
    doc = dict(scope=scope + "; no physical display, audio device or disk IO",
               binary_sha256=hashlib.sha256(executable.read_bytes()).hexdigest(),
               platform=platform.platform(), affinity=sorted(os.sched_getaffinity(0)), receipt=receipt, runs=runs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, separators=(",",":"))+"\n")
    all_ns = sorted(ns for run in runs for ns in run["frames_ns"])
    for mode in dict.fromkeys(schedule):
        rows = [r for r in runs if r["mode"] == mode]
        a = [n for r in rows for n in r["frames_ns"]]
        for q in (.5,.99,.999,1.): print(f"{mode} p{q*100:g}={pct(a,q)/1e6:.6f}ms")
        if mode != "services":
            near=[n for r in rows for i,n in enumerate(r["frames_ns"]) if i//16%2==0]
            far=[n for r in rows for i,n in enumerate(r["frames_ns"]) if i//16%2==1]
            print(f"{mode} near_p50={pct(near,.5)/1e6:.6f} far_p50={pct(far,.5)/1e6:.6f} "
                  f"peak_RSS_KiB={max(r['high_water_bytes'] for r in rows)//1024} "
                  f"over_60Hz={sum(r['missed_60hz'] for r in rows)}/{len(a)}")
    print(f"runs={len(runs)} peak_RSS_KiB={max(r['high_water_bytes'] for r in runs)//1024} "
          f"over_60Hz={sum(r['missed_60hz'] for r in runs)}/{len(all_ns)}")
    if args.max_worst_ms is not None and (not math.isfinite(args.max_worst_ms) or args.max_worst_ms <= 0 or max(all_ns)/1e6 > args.max_worst_ms):
        raise SystemExit("world-service frame budget missed; raw samples retained")


if __name__ == "__main__":
    main()
