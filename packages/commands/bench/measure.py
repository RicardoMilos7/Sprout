#!/usr/bin/env python3
"""Compare singleton batch/undo on two checkouts via temporary locked consumers."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from toolchain import compiler  # noqa: E402

SOURCE = HERE / "singleton_batch.ct"
ORACLE = "PASS 10000 exact authored records, 201 paired samples"
COLS = ("batch_edit", "batch_undo", "direct_edit", "direct_undo")


def digest(file: Path) -> str:
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def provenance(root: Path) -> dict:
    clean = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=all", "--",
                                    "packages/commands", "packages/core", "packages/reflect", "toolchain"], cwd=root, text=True)
    if clean:
        raise SystemExit(f"commit measured command source and toolchain first: {root}")
    return {"commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
            "scene_source_sha256": digest(root / "packages/commands/src/scene.ct"),
            "toolchain_pin": json.loads((root / "toolchain/carrot.json").read_text())}


def build(root: Path, work: Path, carrot: str) -> Path:
    # Normal standalone consumer, not a synthetic workspace example. All
    # manifests/locks/output stay inside this temporary benchmark directory.
    work.mkdir()
    (work / "src").mkdir()
    (work / "src/main.ct").write_bytes(SOURCE.read_bytes())
    dep = (root / "packages/commands").as_posix()
    (work / "carrot.toml").write_text(
        '[package]\nname = "singleton_bench"\nversion = "0.1.0"\nedition = "2027"\n'
        '[dependencies]\nsprout_commands = { path = ' + json.dumps(dep) + ' }\n', encoding="utf-8")
    exe = work / ("bench.exe" if os.name == "nt" else "bench")
    subprocess.run([carrot, "update", str(work), "--offline"], check=True, cwd=work)
    subprocess.run([carrot, "build", str(work), "--release", "--locked", "--offline", "-j", "1", "-o", str(exe)],
                   check=True, cwd=work)
    return exe


def read_run(stdout: str) -> dict:
    lines = stdout.splitlines()
    if lines.count(ORACLE) != 1 or lines[-1] != ORACLE:
        raise ValueError("missing/incomplete exact scene and redo oracle")
    rows = [list(map(int, line.split()[1:])) for line in lines if line.startswith("PAIR ")]
    if len(rows) != 201 or any(len(row) != 4 or min(row) <= 0 for row in rows):
        raise ValueError("expected 201 positive four-column timing pairs")
    summary = {}
    for col, values in zip(COLS, zip(*rows)):
        ordered = sorted(values)
        n = len(ordered)
        summary[col] = {"p50_ns": ordered[(n * 50 + 99) // 100 - 1], "p99_ns": ordered[(n * 99 + 99) // 100 - 1],
                        "max_ns": ordered[-1]}
    return {"summary": summary, "raw_ns": rows, "oracle": ORACLE}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before-root", type=Path, required=True, help="Checked-out exact baseline source tree")
    parser.add_argument("--compiler", help="Pinned compiler executable (or CARROT_BIN)")
    parser.add_argument("--machine-id", required=True, help="Unique nonsecret machine identifier")
    parser.add_argument("--cpu", type=int, help="Optional Linux CPU affinity for both child variants")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not args.machine_id.strip():
        parser.error("machine ID must be nonempty")
    if args.cpu is not None:
        if not hasattr(os, "sched_setaffinity") or args.cpu not in os.sched_getaffinity(0):
            parser.error("requested Linux CPU is unavailable")
        os.sched_setaffinity(0, {args.cpu})
    carrot, receipt = compiler(args.compiler)
    old = args.before_root.resolve(strict=True)
    identity = {"before": provenance(old), "after": provenance(ROOT)}
    if identity["before"]["toolchain_pin"] != identity["after"]["toolchain_pin"]:
        parser.error("compare exact same compiler pins")
    rows = []
    with tempfile.TemporaryDirectory(prefix="sprout-command-bench-") as temp:
        work = Path(temp)
        exe = {"before": build(old, work / "before", carrot), "after": build(ROOT, work / "after", carrot)}
        for variant in ("before", "after", "after", "before"):
            data = subprocess.check_output([str(exe[variant])], text=True, timeout=60)
            rows.append(dict(variant=variant, executable_sha256=digest(exe[variant]), **read_run(data)))
    report = {"workload": "singleton-batch-10000-v1", "machine_id": args.machine_id,
              "system": [platform.system(), platform.release(), platform.machine(), platform.processor()],
              "affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
              "compiler": receipt, "source_sha256": digest(SOURCE), "identity": identity,
              "columns": COLS, "runs": rows}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps([{k: row[k] for k in ("variant", "summary")} for row in rows], indent=2))


if __name__ == "__main__":
    main()
