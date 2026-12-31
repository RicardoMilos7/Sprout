"""Measure the 300,000-entity Stage with the exact compiler, and compare on one host."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from toolchain import ROOT, compiler

POPULATION = 300_000
LINKS = 4096
SAMPLES = 61
METRICS = ("fixed", "publish", "page", "reverse")
BENCH = "packages/game/examples/whole_world.ct"


def parse(text):
    """Refuse incomplete, duplicated, reordered, empty, or mislabeled receipts."""
    rows = [line.split()[1:] for line in text.splitlines() if line.startswith("whole-world ")]
    if [row[0] if row else None for row in rows] != ["population", *METRICS]:
        raise ValueError("whole-world output must contain exactly one population and four timings")
    if any(len(row) != 4 for row in rows):
        raise ValueError("wrong whole-world record width")
    count, links, rss = map(int, rows[0][1:])
    if (count, links) != (POPULATION, LINKS) or rss < 0:
        raise ValueError("whole-world population, links, or RSS are invalid")
    timings = {}
    for kind, a, b, c in rows[1:]:
        median, p99, n = map(int, (a, b, c))
        if not 0 < median <= p99 or n != SAMPLES:
            raise ValueError(f"{kind}: invalid median, tail or sample count")
        timings[kind] = {"median": median, "p99": p99}
    return {"rss_bytes": rss if rss else None, "time_ns": timings}


def regressions(earlier, later):
    """A 10% regression must replicate in every matched before/after pair."""
    if len(earlier) != len(later) or len(earlier) < 3:
        raise ValueError("need at least three matched process pairs")
    problems = []
    for metric in METRICS:
        for quantile in ("median", "p99"):
            old = [p["time_ns"][metric][quantile] for p in earlier]
            new = [p["time_ns"][metric][quantile] for p in later]
            # Integer comparison keeps exactly +10% in budget.
            if all(b * 10 > a * 11 for a, b in zip(old, new)):
                problems.append(f"{metric} {quantile}: {statistics.median(old):.0f} → "
                                f"{statistics.median(new):.0f} ns, more than 10% slower in all pairs")
    return problems


def checked(args, root, env):
    subprocess.run(args, cwd=root, env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--base-root", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pairs", type=int, default=3)
    args = parser.parse_args()
    if args.pairs < 3:
        parser.error("at least three processes are needed")
    head = args.root.resolve()
    base = args.base_root.resolve() if args.base_root else None
    if base and (any((head / p).read_bytes() != (base / p).read_bytes()
                     for p in (BENCH, "toolchain/carrot.json"))):
        parser.error("benchmark source and compiler pin must be identical")
    exe, identity = compiler()
    env = dict(os.environ, CARROT_NO_VERDICT_CACHE="1", CARROT_JOBS="1")
    samples, baseline = [], []

    with tempfile.TemporaryDirectory(prefix="sprout-whole-world-") as directory:
        def build(root, label):
            binary = Path(directory) / (label + (".exe" if os.name == "nt" else ""))
            checked([exe, "build", "packages/game", "--example", "whole_world", "--locked",
                     "--release", "-j1", "-o", str(binary)], root, env)
            return binary

        candidate = build(head, "world-head")
        control = build(base, "world-base") if base else None

        def run(binary, root):
            proc = subprocess.run([str(binary)], cwd=root, env=env, check=True,
                                  text=True, capture_output=True, timeout=180)
            print(proc.stdout, end="")
            receipt = parse(proc.stdout)
            if platform.system() == "Linux" and receipt["rss_bytes"] is None:
                raise ValueError("the Linux fixture did not report nonzero RSS")
            return receipt

        for i in range(args.pairs):
            if control and i % 2 == 0:
                baseline.append(run(control, base))
            samples.append(run(candidate, head))
            if control and i % 2 == 1:
                baseline.append(run(control, base))

    messages = regressions(baseline, samples) if base else []
    report = {"compiler": identity, "host": platform.platform(),
              "entities": POPULATION, "reverse_sources": LINKS,
              "profile": "release", "processes_per_build": args.pairs,
              "samples_per_process": SAMPLES,
              "rss_bytes_per_entity": {
                  key: statistics.median(v) / POPULATION if v else None
                  for key, group in (("after", samples), ("before", baseline))
                  if (v := [p["rss_bytes"] for p in group if p["rss_bytes"] is not None]) or group
              },
              "before": baseline, "after": samples, "regressions": messages}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if messages:
        raise SystemExit("\n".join(messages))


if __name__ == "__main__":
    main()
