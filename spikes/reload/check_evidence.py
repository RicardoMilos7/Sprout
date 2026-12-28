#!/usr/bin/env python3
"""Check all six native reload reports from ONE trusted GitHub Actions run.

This audits measurements, not provenance: download artifacts by run ID. A
synthetic or copied JSON document does not establish a native execution.
"""
from argparse import ArgumentParser
import json
import math
from pathlib import Path
import re
import statistics

HERE = Path(__file__).resolve().parent
PIN = json.loads((HERE.parents[1] / "toolchain/carrot.json").read_text())
NATIVE = {
    "linux-x64": (("Linux-",), {"x86_64", "amd64"}, "x86_64-unknown-linux-gnu"),
    "windows-x64-msvc": (("Windows-",), {"x86_64", "amd64"}, "x86_64-pc-windows-msvc"),
    "macos-arm64": (("macOS-", "Darwin-"), {"arm64", "aarch64"}, "aarch64-apple-darwin"),
}
PROBES = {"real compiler failure", "same path", "missing path", "mismatch", "missing", "duplicate", "reject"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def uint(value, label, floor=0):
    require(type(value) is int and value >= floor, f"invalid {label}")
    return value


def median_delta(values):
    n = max(1, len(values) // 4)
    return statistics.median(values[-n:]) - statistics.median(values[:n])


def finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def validate(report, platform, profile, pin=PIN):
    require(type(report) is dict, "not a report")
    prefixes, arches, triple = NATIVE[platform]
    require(report.get("profile") == profile, "wrong application profile")
    require(str(report.get("target", "")).startswith(prefixes) and
            str(report.get("arch", "")).lower() in arches, "wrong native OS or architecture")
    receipt = str(report.get("carrot", "")).splitlines()
    require(bool(receipt) and receipt[0] == "carrot " + pin["version"], "wrong compiler version")
    fields = dict(line.split(": ", 1) for line in receipt[1:] if ": " in line)
    rev = fields.get("commit", "")
    require(fields.get("target") == triple, "wrong compiler host triple")
    require(re.fullmatch(r"[a-f0-9]{12,40}", rev) and pin["commit"].startswith(rev)
            and fields.get("llvm", "").startswith(pin["llvm_series"] + "."), "wrong compiler source or LLVM")

    measured = uint(report.get("measured_swaps"), "measured swaps", 1000)
    require(measured <= 1_000_000, "too many measurements to audit")
    total = measured + uint(report.get("warmup_swaps"), "warmup swaps", 1)
    uint(report.get("pid"), "native process id", 1)
    require(set(report.get("failure_probes", [])) == PROBES and
            len(report["failure_probes"]) == len(PROBES), "missing or repeated failure probes")
    require(report.get("retired_artifacts_removed") == total, "retired artifact count mismatch")
    require(report.get("linux_exact_live_image_checks") == (total if platform == "linux-x64" else 0),
            "missing or inapplicable Linux mapping observations")
    require(report.get("darwin_dyld_pair_checks") == (total if platform == "macos-arm64" else 0),
            "missing or inapplicable dyld observations")
    # Initial + the eight exercised v1 ticks; newly swapped v2/v1 add 3/1.
    require(report.get("final_score") == 18 + 4*(total//2) + 3*(total%2), "final game state mismatch")
    timings = report.get("host_swap_us", {})
    vals = [timings.get(k) for k in ("p50", "p99", "worst")]
    require(all(finite(v) for v in vals) and 0 <= vals[0] <= vals[1] <= vals[2], "invalid swap timings")

    samples = report.get("memory_samples")
    require(isinstance(samples, list), "missing raw native memory samples")
    expected = list(range(0, measured + 1, 10))
    if expected[-1] != measured:
        expected.append(measured)
    require(len(samples) == len(expected) and all(type(row) is dict and type(row.get("cycle")) is int and
            row["cycle"] == cycle for cycle, row in zip(expected, samples)), "missing or misordered raw sample")
    keys = {"rss_kib"} if platform == "macos-arm64" else {"rss_kib", "private_kib"}
    require(all(set(s) == keys | {"cycle"} for s in samples), "wrong platform memory counters")
    # Only macOS carries a control: a C program that made the same loads and unloads.
    control = report.get("control_memory_samples")
    base = dict.fromkeys(keys, 0)
    if platform == "macos-arm64":
        require(isinstance(control, list) and len(control) == len(expected) and all(
            type(row) is dict and set(row) == keys | {"cycle"} and row["cycle"] == cycle
            for cycle, row in zip(expected, control)), "missing or misordered control sample")
        base = {k: median_delta([uint(s[k], "control " + k, 1) for s in control]) for k in keys}
        require(report.get("control_median_delta_kib") == base, "control summary disagrees with raw samples")
    else:
        require(control is None, "inapplicable control samples")
    actual = report.get("memory_kib")
    require(type(actual) is dict and set(actual) == keys, "missing platform memory summary")
    for key in sorted(keys):
        values = [uint(s[key], key, 1) for s in samples]
        delta = median_delta(values)
        summary = {"start": values[0], "end": values[-1], "min": min(values), "max": max(values),
                   "first_to_last_quarter_median_delta": delta}
        require(actual[key] == summary, f"{key} summary disagrees with raw samples")
        require(delta - base[key] <= 32, f"{key} grew by {delta} KiB, {base[key]} KiB of it the system "
                "loader's; the soak allows at most 32 KiB beyond that")
    return measured, vals[0], vals[1]


def read(path):
    if not path.is_file():
        raise ValueError(f"missing report {path}")
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError(f"oversized report {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def provenance(ci):
    require(type(ci) is dict, "missing hosted run identity (choose one run's artifacts)")
    require(str(ci.get("repository", "")).lower() == "ricardomilos7/sprout", "not the Sprout repository")
    require(re.fullmatch(r"[a-f0-9]{40}", str(ci.get("commit", ""))) and
            re.fullmatch(r"[1-9][0-9]*", str(ci.get("run_id", ""))) and
            re.fullmatch(r"[1-9][0-9]*", str(ci.get("attempt", ""))), "invalid hosted run identity")
    return (ci["repository"].lower(), ci["commit"], str(ci["run_id"]), str(ci["attempt"]))


def audit(directory, for_platform=None, *, pin=PIN):
    rows, sources = [], []
    for platform in ([for_platform] if for_platform else NATIVE):
        for profile in ("debug", "release"):
            base = directory if for_platform else directory / ("reload-" + platform)
            path = base / f"reload-{profile}.json"
            try:
                report = read(path)
                rows.append((platform, profile, *validate(report, platform, profile, pin=pin)))
                sources.append(report.get("ci"))
            except (OSError, KeyError, TypeError, ValueError, OverflowError) as err:
                raise ValueError(f"{platform}/{profile}: {err}") from err
    # A standalone pair can be produced locally. The aggregate gate requires
    # actual hosted receipts, all for the same repository/commit/run/attempt.
    if not for_platform or any(s is not None for s in sources):
        require(len({provenance(s) for s in sources}) == 1, "reports come from different runs")
    return rows


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--platform", choices=NATIVE, help="check a single unzipped matrix artifact, not all OSes")
    args = parser.parse_args()
    try:
        for host, profile, cycles, median, p99 in audit(args.directory, args.platform):
            print(f"{host} {profile}: {cycles} measured native swaps, p50 {median:g} µs, p99 {p99:g} µs")
    except ValueError as err:
        parser.exit(1, f"Reload gate incomplete: {err}\n")
