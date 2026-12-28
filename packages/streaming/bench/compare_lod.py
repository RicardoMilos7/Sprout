#!/usr/bin/env python3
"""Same-host Linux CPU comparison. Every single frame contributes verified output."""
import argparse
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]
ORACLE = "verified,65536,16739842574780021115,158143,146021,414865,794745"
FRAME_NS = 16_666_667


def one(binary, mode):
    # wait4(pid) is the individual process high water, unlike the cumulative
    # max of all children of this Python process. Linux ru_maxrss is KiB.
    with tempfile.TemporaryFile() as output:
        p = subprocess.Popen([binary, mode], stdout=output)
        _, status, usage = os.wait4(p.pid, 0)
        p.returncode = os.waitstatus_to_exitcode(status)
        if p.returncode:
            raise RuntimeError(f"{binary} {mode}: {p.returncode}")
        output.seek(0)
        lines = output.read().decode().splitlines()
    if len(lines) != 66 or lines[0] != ORACLE or any(not v.startswith("ns,") for v in lines[1:]):
        raise ValueError(f"{mode}: wrong complete sweep oracle or missing frames")
    samples = [int(x[3:]) for x in lines[1:]]
    if any(v <= 0 for v in samples):
        raise ValueError("nonpositive frame time")
    return {"frames_ns": samples, "process_peak_rss_bytes": usage.ru_maxrss * 1024}


def traits(rows):
    a = sorted(t for r in rows for t in r["frames_ns"])
    def percentile(q):
        return a[math.ceil(q * len(a)) - 1]
    return {"samples": len(a), "p50_ns": percentile(.5), "p99_ns": percentile(.99),
            # One empirical point cannot distinguish p99.9 from worst here.
            "p999_ns": percentile(.999) if len(a) >= 1000 else None,
            "worst_ns": a[-1], "above_60hz_selection_only": sum(v > FRAME_NS for v in a),
            "max_process_peak_rss_bytes": max(r["process_peak_rss_bytes"] for r in rows)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--before", required=True, type=Path)
    p.add_argument("--after", required=True, type=Path)
    p.add_argument("--before-rev", required=True)
    p.add_argument("--after-rev", required=True)
    p.add_argument("--cpu", required=True, type=int)
    p.add_argument("--rounds", default=18, type=int)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    if platform.system() != "Linux" or a.rounds < 6 or a.rounds % 6:
        p.error("requires Linux and a positive multiple of six rounds (complete counterbalancing)")
    os.sched_setaffinity(0, {a.cpu})
    lanes = {"original": (a.before.resolve(), "per-object"), "direct": (a.after.resolve(), "per-object"),
             "prepared": (a.after.resolve(), "prepared")}
    raw = {k: [] for k in lanes}
    order = list(itertools.permutations(lanes))
    for r in range(a.rounds):
        for k in order[r % len(order)]:
            raw[k].append(one(*lanes[k]))
    results = {k: traits(rows) for k, rows in raw.items()}
    for k in ("direct", "prepared"):
        ratios = [statistics.median(v["frames_ns"]) / statistics.median(ref["frames_ns"])
                  for v, ref in zip(raw[k], raw["original"])]
        results[k]["paired_median_ratio"] = statistics.median(ratios)
        results[k]["faster_median_rounds"] = sum(r < 1 for r in ratios)
    digest = lambda pth: hashlib.sha256(pth.read_bytes()).hexdigest()
    pin = json.loads((ROOT / "toolchain/carrot.json").read_text())["commit"]
    data = {"schema": 1, "oracle": ORACLE, "samples_per_process": 65, "warmup_frames": 8, "rounds": a.rounds,
            "cpu_affinity": a.cpu, "host": [platform.system(), platform.release(), platform.machine()],
            "carrot_commit": pin, "source_revisions": {"before": a.before_rev, "after": a.after_rev},
            "source_sha256": digest(ROOT / "packages/streaming/bench/lod_sweep/src/main.ct"),
            "binary_sha256": {"before": digest(a.before), "after": digest(a.after)}, "results": results, "raw": raw}
    a.out.write_text(json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
