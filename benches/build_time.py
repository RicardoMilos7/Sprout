"""Measure release example builds with cold project and warm dependency caches."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from toolchain import ROOT, compiler

EXPECTED = "ticks 3; dropped 2; remainder 3000000 ns"
WORKLOAD = "core-fixed-clock-release-v1"
LIMIT = 1.10


def run_pair(root, exe, home, work):
    env = dict(os.environ, CARROT_HOME=str(home), CARROT_TARGET_DIR=str(work / "target"),
               CARROT_STD_CACHE_DIR=str(home / "cache/std"), CARROT_JOBS="1")
    out = work / ("clock.exe" if os.name == "nt" else "clock")
    cmd = [exe, "build", "packages/core", "--release", "--example", "fixed_clock",
           "--locked", "-j", "1", "-o", str(out)]
    samples = []
    for _ in range(2):
        start = time.perf_counter_ns()
        subprocess.run(cmd, check=True, cwd=root, env=env, stdout=subprocess.DEVNULL)
        samples.append((time.perf_counter_ns() - start) / 1e6)
        # Execution and validation are outside the timed interval.
        text = subprocess.check_output([str(out)], text=True, env=env).strip()
        if text != EXPECTED:
            raise SystemExit(f"incorrect executable result: {text!r}")
    return samples


def summarize(series):
    return {"median_ms": statistics.median(series),
            "p99_ms": sorted(series)[math.ceil(len(series) * .99) - 1]}


def compare(base, current):
    keys = ("workload", "machine_id", "system", "compiler", "sample_pairs")
    for key in keys:
        if base[key] != current[key]:
            raise SystemExit(f"refusing unlike baselines: {key} differs")
    for variant in ("cold_project", "warm_project"):
        for metric in ("median_ms", "p99_ms"):
            old = base[variant][metric]
            new = current[variant][metric]
            if new > old * LIMIT:
                raise SystemExit(f"{variant} {metric}: {old:.2f} -> {new:.2f} ms (>10%)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--compiler")
    parser.add_argument("--machine-id", required=True,
                        help="Unique, nonsecret ID of THIS machine (not a runner label)")
    parser.add_argument("--samples", type=int, default=21)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--baseline", type=Path,
                        help="JSON collected on the same machine; fail above +10%")
    args = parser.parse_args()
    if args.samples < 5 or not args.machine_id.strip():
        parser.error("use at least five pairs and a nonempty machine ID")
    exe, receipt = compiler(args.compiler)
    root = args.root.resolve()
    git = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    core_tree = subprocess.check_output(["git", "rev-parse", "HEAD:packages/core"], cwd=root, text=True).strip()
    # Record a tree identity that still resolves after cherry-picking the measured change.
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=all", "--",
                                     "carrot.toml", "toolchain/carrot.json", "packages/core"],
                                    cwd=root, text=True)
    if dirty:
        parser.error("commit the workload and pin before recording its benchmark")
    with tempfile.TemporaryDirectory(prefix="sprout-build-bench-") as directory:
        tmp = Path(directory)
        home = tmp / "home"
        home.mkdir()
        warm = tmp / "preflight"
        warm.mkdir()
        run_pair(root, exe, home, warm)
        samples = []
        for i in range(args.samples):
            work = tmp / str(i)
            work.mkdir()
            samples.append(run_pair(root, exe, home, work))
    cold, warm = zip(*samples)
    result = dict(workload=WORKLOAD, machine_id=args.machine_id,
                  system=[platform.system(), platform.release(), platform.machine()],
                  compiler=receipt, sprout_commit=git, core_source_tree=core_tree, sample_pairs=len(samples),
                  cold_project=summarize(cold), warm_project=summarize(warm),
                  raw_ms=samples)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("sample_pairs", "cold_project", "warm_project")}))
    if args.baseline:
        compare(json.loads(args.baseline.read_text(encoding="utf-8")), result)


if __name__ == "__main__":
    main()
