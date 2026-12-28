"""Measure native Studio's real first 3D GPU submission in fresh processes.

Only Mesa's shader cache location is controlled. A cache-empty Mesa run is not
a cleared DX12/Metal driver cache or a cold OS filesystem. Data is reported as
observed; no speedup is manufactured when native cache reuse is unavailable.
"""
import argparse
import json
import os
import re
from pathlib import Path
import statistics
import subprocess
import tempfile


def metrics(output, prefix):
    rows = [line for line in output.splitlines() if line.startswith(prefix + " ")]
    if len(rows) != 1:
        raise ValueError(f"expected exactly one {prefix} record; got {len(rows)}")
    record = (word.split("=", 1) for word in rows[0].split()[1:])
    return {name: (int(value) if value.isdecimal() else value) for name, value in record}


def measure(binary, project, cache, mesa_stats=False):
    env = os.environ.copy()
    env["MESA_SHADER_CACHE_DIR"] = str(cache)
    if mesa_stats:
        env["MESA_SHADER_CACHE_SHOW_STATS"] = "true"
    result = subprocess.run(
        [str(binary), "--project", str(project), "--profile-3d-startup"],
        env=env, text=True, capture_output=True, timeout=100, check=False,
    )
    if result.returncode:
        raise SystemExit(f"Studio exited {result.returncode}:\n{result.stdout}\n{result.stderr}")
    tab = metrics(result.stdout, "FIRST_3D_TAB")
    stages = metrics(result.stdout, "FIRST_3D")
    if (tab["owner_input"], tab["same_device"], tab["surface"]) != ("accepted", "verified", "offscreen"):
        raise ValueError("the owner-input, same-device or real offscreen oracle was not reported")
    adapter = next(line for line in result.stdout.splitlines() if line.startswith("FIRST_3D_ADAPTER "))
    row = dict(adapter=adapter, **tab, **stages)
    if mesa_stats:
        # Mesa can print one line per internal cache at process exit. Never
        # mistake an unsupported driver or suppressed statistics for zero misses.
        counters = re.findall(r"disk shader cache:\s+hits\s*=\s*(\d+),\s*misses\s*=\s*(\d+)",
                              result.stdout + "\n" + result.stderr)
        row["mesa_disk_caches"] = [dict(hits=int(h), misses=int(m)) for h, m in counters] or None
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--project", type=Path, default=Path("editor/demo"))
    parser.add_argument("--pairs", type=int, default=3)
    parser.add_argument("--mesa-stats", action="store_true",
                        help="include Mesa’s own disk shader cache hits/misses, if the driver reports them")
    parser.add_argument("--budget-ms", type=int,
                        help="fail if a launch's median time to a real 3D frame is longer")
    args = parser.parse_args()
    if not 1 <= args.pairs <= 30:
        parser.error("--pairs must be between 1 and 30")
    rows = []
    for pair in range(args.pairs):
        with tempfile.TemporaryDirectory(prefix="sprout-shader-cache-") as cache:
            for launch in ("first", "second"):
                row = measure(args.binary.resolve(), args.project.resolve(), cache, args.mesa_stats)
                rows.append(dict(pair=pair + 1, launch=launch, **row))
    medians = {
        launch: {metric: statistics.median(r[metric] for r in rows if r["launch"] == launch)
                 for metric in ("launch_us", "loading_frame_us", "worker_total_us",
                                "first_real_frame_us", "same_process_reopen_us")}
        for launch in ("first", "second")
    }
    print(json.dumps({"scope": "offscreen GPU; first/second process share one private Mesa cache per pair",
                      "rows": rows, "median_us": medians}, indent=2))
    if args.budget_ms is not None:
        for launch, row in medians.items():
            if row["first_real_frame_us"] > args.budget_ms * 1000:
                raise SystemExit(f"{launch} launch: first 3D frame took {row['first_real_frame_us'] / 1000:.0f} ms, "
                                 f"over the {args.budget_ms} ms budget")


if __name__ == "__main__":
    main()
