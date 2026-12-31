"""Measure public game Stage operations and gate warm heap use; no synthetic ECS."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from toolchain import ROOT, compiler

SIZES = (1000, 10000, 100000)
ONCE = {"spawn", "spawn-compare", "remove", "remove-compare"}
FRAMED = {"idle-frame", "iterate", "move-compare"}
BURST = {"events", "events-compare"}
OPS = ONCE | FRAMED | BURST
# A 99th percentile is one or two samples: a few microseconds of a shared
# machine are not a slower game. The median has no such allowance, except in the
# phases that run once in a process: there one more request to the system for
# memory, which depends on what was freed before, is as long as the whole phase
# at 1,000 entities. Code that is slower for each entity shows at the larger sizes.
JITTER_NS = {"median": 0, "p99": 20_000}


def allowance(op, metric):
    return JITTER_NS["p99"] if op in ONCE else JITTER_NS[metric]
INPUTS = ("packages", "spikes/game-scale", "toolchain/carrot.json")


def records(output, mode):
    rows = []
    for line in output.splitlines():
        if line.startswith("stage-scale "):
            label, tag, n, op, items, ns, allocs = line.split()
            n, items, ns, allocs = map(int, (n, items, ns, allocs))
            if tag != mode or n not in SIZES or op not in OPS or min(items, ns) <= 0 or allocs < 0:
                raise ValueError(f"invalid benchmark record: {line}")
            rows.append((n, op, items, ns, allocs))
    return rows


def validate(rows, n, frames):
    grouped = defaultdict(list)
    for count, op, items, duration, allocs in rows:
        if count != n or (op != "events" and items != n):
            raise ValueError(f"wrong workload size: {count} {op} {items}")
        grouped[op].append((items, duration, allocs))
    for op in OPS:
        expected = 1 if op in ONCE else frames if op in FRAMED else math.ceil(n / 1024)
        if len(grouped[op]) != expected:
            raise ValueError(f"{n} {op}: expected {expected} samples, got {len(grouped[op])}")
    expected_bursts = [min(1024, n - i) for i in range(0, n, 1024)]
    if [r[0] for r in grouped["events"]] != expected_bursts:
        raise ValueError(f"{n}: event bursts do not cover the population once")
    return grouped


def summary(samples):
    return {"median": statistics.median(samples),
            "p99": sorted(samples)[math.ceil(len(samples) * 0.99) - 1],
            "samples": len(samples)}


def verify(receipt, base=None):
    problems = []
    for n in SIZES:
        ops = receipt["results"][str(n)]
        for op in sorted(FRAMED):
            requests = ops[op]["max_heap_requests"]
            if requests != 0:
                problems.append(f"{n} warmed {op}: {requests} heap requests, budget 0")
        if not ops["spawn"]["max_heap_requests"] or not ops["remove-compare"]["max_heap_requests"]:
            problems.append(f"{n}: workload did not see known allocating phases in the instrumented build")
    if base:
        for key in ("workload", "machine_id", "system", "compiler", "processes", "frames"):
            if base[key] != receipt[key]:
                raise ValueError(f"unmatched benchmark receipts: {key}")
        for n in SIZES:
            for op in sorted(OPS):
                for metric in ("median", "p99"):
                    a = base["results"][str(n)][op]["time_ns"][metric]
                    b = receipt["results"][str(n)][op]["time_ns"][metric]
                    if b > a * 1.10 and b - a > allowance(op, metric):
                        problems.append(f"{n} {op} {metric}: {a/1e6:.4f} -> {b/1e6:.4f}{SLOWER}")
    return problems


SLOWER = " ms, over 10%"


def repeated(errors, earlier):
    """Of several measured pairs, a slower time counts only if all show it; any
    other problem always counts."""
    places = {e.split(":")[0] for e in earlier if e.endswith(SLOWER)}
    return [e for e in errors if not e.endswith(SLOWER) or e.split(":")[0] in places]


def finish(errors, confirms):
    for pair in confirms:
        before, after = (json.loads(p.read_text()) for p in pair)
        errors = repeated(errors, verify(after, before))
    if errors:
        raise SystemExit("\n".join(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--compiler")
    parser.add_argument("--machine-id", default="", help="Unique, nonsecret execution-host identifier")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--confirms", type=Path, nargs=2, metavar=("BEFORE", "AFTER"), action="append", default=[],
                        help="an earlier pair: only times that were slower there too are an error")
    parser.add_argument("--compare", type=Path, nargs=2, metavar=("BEFORE", "AFTER"),
                        help="compare two receipts and measure nothing, for a pair that was measured in the other order")
    parser.add_argument("--frames", type=int, default=21)
    parser.add_argument("--processes", type=int, default=5)
    args = parser.parse_args()
    if args.compare:
        before, after = (json.loads(p.read_text()) for p in args.compare)
        finish(verify(after, before), args.confirms)
        return
    if not args.out:
        parser.error("--out is needed to measure")
    if args.frames < 5 or args.processes < 3 or not args.machine_id.strip():
        parser.error("need at least five measured frames, three processes, and a machine identity")
    exe, identity = compiler(args.compiler)
    root = args.root.resolve()
    pkg = root / "spikes/game-scale"
    env = dict(os.environ, CARROT_NO_VERDICT_CACHE="1", CARROT_JOBS="1")
    def run(command):
        return subprocess.check_output(command, cwd=root, env=env, text=True, timeout=1800)
    def source_identity():
        # A dirty or moving source tree cannot be attributed to a commit. Do
        # not require generated/ignored binaries or unrelated docs to be clean.
        if run(["git", "status", "--porcelain", "--untracked-files=normal", "--", *INPUTS]).strip():
            raise SystemExit("commit benchmark fixtures, toolchain and package sources before recording")
        return (run(["git", "rev-parse", "HEAD"]).strip(),
                {p: run(["git", "rev-parse", "HEAD:" + p]).strip() for p in INPUTS})
    before = source_identity()
    synthetic = hashlib.sha256()
    for path in sorted((pkg / "src").glob("*.ct")):
        synthetic.update(path.read_bytes())
    raw = {"time": [], "alloc": []}
    results = {}
    with tempfile.TemporaryDirectory(prefix="sprout-stage-scale-") as work:
        binary = Path(work) / ("stage-scale.exe" if os.name == "nt" else "stage-scale")
        run([exe, "build", str(pkg), "--release", "--locked", "-j1", "-o", str(binary)])
        for n in SIZES:
            groups = defaultdict(list)
            for _ in range(args.processes):
                rows = records(run([str(binary), str(n), str(args.frames)]), "time")
                raw["time"].extend(rows)
                for op, samples in validate(rows, n, args.frames).items():
                    groups[op].extend(s[1] for s in samples)
            results[str(n)] = {op: {"time_ns": summary(samples)} for op, samples in groups.items()}
        # One independent native checking-allocator process per size; never
        # substitute these instrumented timings for the normal release binary.
        output = run([exe, "test", str(pkg), "--lib", "--release", "--locked", "-j1",
                      "--metrics", "--format", "json", "-v", "--timeout", "900000"])
    passes = [j for j in map(json.loads, output.splitlines()) if j.get("event") == "test_passed" and not j.get("cached")]
    if len(passes) != len(SIZES):
        raise SystemExit("missing fresh allocation tests: " + output)
    covered = set()
    for test in passes:
        rs = records(test.get("stdout", ""), "alloc")
        if not rs or rs[0][0] in covered:
            raise SystemExit("duplicate or unreported allocation case: " + test["name"])
        n = rs[0][0]
        covered.add(n)
        raw["alloc"].extend(rs)
        for op, batch in validate(rs, n, 9).items():
            results[str(n)][op]["max_heap_requests"] = max(s[2] for s in batch)
    if source_identity() != before:
        raise SystemExit("source changed while the benchmark was running; no receipt written")
    git_sha, inputs = before
    receipt = {"schema": 1, "workload": synthetic.hexdigest(), "compiler": identity,
               "machine_id": args.machine_id, "source_objects": inputs, "sprout_commit": git_sha, "processes": args.processes,
               "frames": args.frames, "system": [platform.system(), platform.release(), platform.machine()],
               "results": results, "raw_records": raw}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(receipt, separators=(",", ":"), sort_keys=True) + "\n")
    for n in SIZES:
        for op, stats in sorted(results[str(n)].items()):
            print(f"{n:>6} {op:>15}: {stats['time_ns']['median']/1e6:9.3f} ms p50,"
                  f" {stats['time_ns']['p99']/1e6:9.3f} ms p99; {stats['max_heap_requests']} max heap requests")
    errors = verify(receipt, json.loads(args.baseline.read_text()) if args.baseline else None)
    finish(errors, args.confirms)


if __name__ == "__main__":
    main()
