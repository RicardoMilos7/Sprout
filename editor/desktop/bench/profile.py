#!/usr/bin/env python3
"""Collect actual Studio profiling receipts from a pinned, release-built executable."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
from queue import Empty, Queue
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from toolchain import compiler  # noqa: E402

WORKLOAD = "studio-10000-entity-input-v1"
DISTRIBUTIONS = {"small-ready": 5, "select": 100, "page-next": 100, "nudge": 100, "undo": 100}
STARTUP_FIELDS = {"open_ns", "model_ns", "first_commit_ns", "workers_ns", "ready_ns", "nodes"}
LATENCY_FIELDS = {"samples", "p50_ns", "p99_ns", "max_ns"}
IDLE_FIELDS = {"wall_ns", "pumps", "redraws", "min_wait_ms"}
GPU_FIELDS = {"device_renderer_ns", "first_fenced_frame_ns"}
PASS = "PASS actual Studio interaction oracle; no user project, game code, or physical display involved"


def require(ok: bool, why: str) -> None:
    if not ok:
        raise ValueError(why)


def fields(line: str, expected: set[str]) -> dict:
    result = {}
    for token in line.split():
        name, sep, value = token.partition("=")
        require(bool(sep) and name not in result, f"malformed/duplicate field: {token}")
        result[name] = int(value)
        require(math.isfinite(result[name]) and result[name] >= 0, f"bad metric: {token}")
    require(result.keys() == expected, f"missing/unexpected fields: {result.keys() ^ expected}")
    return result


def summarize(values: list[int]) -> dict:
    values = sorted(values)
    require(bool(values) and min(values) >= 0, "empty/invalid timing distribution")
    n = len(values)
    return {"samples": n, "p50_ns": values[(n * 50 + 99) // 100 - 1],
            "p99_ns": values[(n * 99 + 99) // 100 - 1], "max_ns": values[-1]}


def parse(stdout: str, gpu: bool) -> dict:
    """Reject truncated, repeated, inconsistent or non-oracled native receipts."""
    lines = stdout.splitlines()
    require(lines.count(PASS) == 1, "missing/duplicate interaction correctness oracle")
    expected = f"PROFILE entities=10000 dimensions=1180x760 samples_per_action=100 warmup=4 gpu={str(gpu).lower()}"
    require([line for line in lines if line.startswith("PROFILE ")] == [expected], "wrong workload identity")
    startup: dict[str, list[dict]] = {"small": [], "large": []}
    distributions, raw = {}, {}
    idle = None
    idle_begin = False
    gpu_startup, adapter = None, None
    for line in lines:
        if line.startswith("STARTUP "):
            _, label, rest = line.split(" ", 2)
            row = fields(rest, STARTUP_FIELDS)
            require(0 < row["nodes"] < 1024, "unbounded/missing UI tree")
            require(row["ready_ns"] > 0 and row["ready_ns"] >= sum(row[k] for k in STARTUP_FIELDS - {"nodes", "ready_ns"}),
                    "startup phase sum exceeds elapsed readiness")
            startup[label].append(row)
        elif line.startswith("LATENCY "):
            _, label, rest = line.split(" ", 2)
            require(label in DISTRIBUTIONS and label not in distributions, f"unknown/duplicate latency {label}")
            distributions[label] = fields(rest, LATENCY_FIELDS)
        elif line.startswith("RAW "):
            _, label, rest = line.split(" ", 2)
            require(label in DISTRIBUTIONS and label not in raw, f"unknown/duplicate raw distribution {label}")
            raw[label] = [int(value) for value in rest.split(",")]
        elif line == "IDLE_BEGIN":
            require(not idle_begin and idle is None, "duplicate or late idle boundary")
            idle_begin = True
        elif line.startswith("IDLE "):
            require(idle is None and idle_begin, "duplicate/missing idle boundary")
            idle = fields(line[5:], IDLE_FIELDS)
            require(idle["wall_ns"] >= 3_000_000_000 and idle["pumps"] > 0 and idle["redraws"] == 0
                    and 0 <= idle["min_wait_ms"] <= 250, "invalid idle oracle")
        elif line.startswith("GPU adapter: "):
            require(adapter is None, "duplicate adapter")
            adapter = line[13:]
            require(bool(adapter) and "software=" in adapter and "backend=" in adapter, "missing adapter identity")
        elif line.startswith("GPU_STARTUP "):
            require(gpu_startup is None, "duplicate GPU startup receipt")
            gpu_startup = fields(line[12:], GPU_FIELDS)
    require(len(startup["small"]) == 5 and len(startup["large"]) == 1 and idle is not None, "incomplete startup/idle receipt")
    require(distributions.keys() == raw.keys() == DISTRIBUTIONS.keys(), "missing distributions")
    for label, count in DISTRIBUTIONS.items():
        require(len(raw[label]) == count and summarize(raw[label]) == distributions[label], f"inconsistent samples for {label}")
    require(sorted(s["ready_ns"] for s in startup["small"]) == sorted(raw["small-ready"]), "startup/raw mismatch")
    require((adapter is not None and gpu_startup is not None) if gpu else (adapter is None and gpu_startup is None),
            "GPU-completion mode did not match request")
    return {"startup": startup, "distributions": distributions, "raw_ns": raw,
            "idle": idle, "adapter": adapter, "gpu_startup": gpu_startup}


def compare(base: dict, current: dict) -> list[str]:
    """Compare only identical protocols, machines, compiler receipts and GPU adapters."""
    for name in ("workload", "machine_id", "system", "execution", "compiler", "mode", "repeat", "adapter"):
        require(base[name] == current[name], f"refusing unlike baselines: {name} differs")
    failures = []
    for label in DISTRIBUTIONS:
        for metric in ("p50_ns", "p99_ns"):
            before, after = base["pooled"][label][metric], current["pooled"][label][metric]
            if after * 10 > before * 11:
                failures.append(f"{label} {metric}: {before / 1e6:.3f} -> {after / 1e6:.3f} ms (>10%)")
    return failures


def windows_counters(pid: int) -> dict | None:
    import ctypes
    from ctypes import wintypes
    sys.path.insert(0, str(ROOT / "spikes/reload"))
    from measure import usage
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(ctypes.c_uint64)] * 4
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    process = kernel32.OpenProcess(0x1000, False, pid)
    if not process:
        return None
    try:
        made, ended, system, user = (ctypes.c_uint64() for _ in range(4))
        if not kernel32.GetProcessTimes(process, *map(ctypes.byref, (made, ended, system, user))):
            return None
    finally:
        kernel32.CloseHandle(process)
    # In units of 100 ns, but charged by the clock interrupt: 64 times a second.
    return {"cpu_ticks": round((system.value + user.value) / 156250), "ticks_per_second": 64,
            "resident_bytes": usage(pid)["rss_kib"] * 1024}


def process_counters(pid: int) -> dict | None:
    """Only inspect the child we created; no polling other users' processes."""
    if platform.system() == "Windows":
        return windows_counters(pid)
    if platform.system() != "Linux":
        return None
    try:
        # comm can contain spaces and parentheses. Fields 14 and 15 report
        # aggregate user and system ticks for the process, including threads.
        stat = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        rss = Path(f"/proc/{pid}/statm").read_text().split()[1]
        hz = os.sysconf("SC_CLK_TCK")
        page = os.sysconf("SC_PAGE_SIZE")
        ticks = int(stat[11]) + int(stat[12])
        resident = int(rss) * page
        require(hz > 0 and resident > 0 and ticks >= 0, "invalid OS process counters")
        return {"cpu_ticks": ticks, "ticks_per_second": hz, "resident_bytes": resident}
    except (OSError, ValueError, IndexError):
        return None


def idle_process_metrics(before: dict | None, after: dict | None, wall_ns: int) -> dict:
    if before is None or after is None:
        return {"available": False, "reason": "OS process counters unavailable (Linux and Windows only)"}
    require(before["ticks_per_second"] == after["ticks_per_second"] and after["cpu_ticks"] >= before["cpu_ticks"],
            "process CPU counter changed unexpectedly")
    cpu_ticks = after["cpu_ticks"] - before["cpu_ticks"]
    hz = before["ticks_per_second"]
    return {"available": True, "source": f"{platform.system().lower()}-child-at-idle-boundaries", "before": before, "after": after,
            "cpu_percent_one_core": cpu_ticks / hz / (wall_ns / 1e9) * 100.0,
            "cpu_percent_quantum": 1 / hz / (wall_ns / 1e9) * 100.0}


def collect_one(command: list[str], gpu: bool) -> dict:
    # The native child blocks on go/done only in this explicit collector mode.
    # The child's CPU counters bracket the real idle loop without polling it.
    # Redirect stderr to a file so a native diagnostic cannot fill a pipe.
    env = dict(os.environ, SPROUT_PROFILE_IDLE_HANDSHAKE="1")
    with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as errors:
        with subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=errors, text=True, bufsize=1) as proc:
            received: Queue = Queue()
            assert proc.stdout is not None and proc.stdin is not None

            def reader():
                try:
                    for line in proc.stdout:
                        received.put(line)
                finally:
                    received.put(None)

            thread = threading.Thread(target=reader, daemon=True)
            thread.start()
            lines = []
            before = after = None
            begun = ended = False
            deadline = time.monotonic() + 180
            try:
                while True:
                    line = received.get(timeout=max(0.01, deadline - time.monotonic()))
                    if line is None:
                        break
                    lines.append(line)
                    if line.rstrip("\r\n") == "IDLE_BEGIN":
                        require(not begun, "duplicate idle handshake")
                        begun = True
                        before = process_counters(proc.pid)
                        proc.stdin.write("go\n")
                        proc.stdin.flush()
                    elif line.startswith("IDLE "):
                        require(begun and not ended, "missing/duplicate idle handshake")
                        ended = True
                        after = process_counters(proc.pid)
                        proc.stdin.write("done\n")
                        proc.stdin.flush()
                    if time.monotonic() > deadline:
                        raise TimeoutError("Studio profile exceeded 180s")
                code = proc.wait(timeout=max(0.01, deadline - time.monotonic()))
                require(code == 0 and begun and ended, f"Studio profile failed (exit {code}; handshake {begun}/{ended})")
                result = parse("".join(lines), gpu)
                result["process_idle"] = idle_process_metrics(before, after, result["idle"]["wall_ns"])
                return result
            except (ValueError, Empty, TimeoutError, OSError, subprocess.TimeoutExpired):
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                errors.seek(0)
                sys.stderr.write("".join(lines) + errors.read())
                raise


def collect(exe: Path, gpu: bool, repeat: int) -> list[dict]:
    flag = "--profile-editor-gpu" if gpu else "--profile-editor"
    return [collect_one([str(exe), flag], gpu) for _ in range(repeat)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", help="Pinned compiler executable (or CARROT_BIN)")
    parser.add_argument("--binary", type=Path, help="Use an already-built release executable")
    parser.add_argument("--source-commit", help="Required explicit source commit for an already-built executable")
    parser.add_argument("--machine-id", required=True, help="Unique nonsecret machine identifier, NOT a generic runner name")
    parser.add_argument("--gpu", action="store_true", help="Require actual Studio GPU rendering and queue completion")
    parser.add_argument("--repeat", type=int, default=3, help="1–30 independent child runs (default 3)")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, help="Compare an identical machine/protocol to a previous raw receipt")
    args = parser.parse_args()
    if not 1 <= args.repeat <= 30 or not args.machine_id.strip() or bool(args.binary) != bool(args.source_commit):
        parser.error("1–30 repeats, a machine ID, and --binary/--source-commit together are required")
    carrot, receipt = compiler(args.compiler)
    rev = subprocess.check_output(["git", "rev-parse", "--verify", args.source_commit or "HEAD"], cwd=ROOT, text=True).strip()
    with tempfile.TemporaryDirectory(prefix="sprout-studio-bench-") as temp:
        if args.binary:
            binary = args.binary.resolve(strict=True)
        else:
            dirty = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=all", "--",
                                             "carrot.toml", "carrot.lock", "toolchain", "editor", "packages"], cwd=ROOT, text=True)
            if dirty:
                parser.error("commit all measured source and the pinned lock before building a benchmark")
            binary = Path(temp) / ("studio.exe" if os.name == "nt" else "studio")
            subprocess.run([carrot, "build", "editor/desktop", "--locked", "--release", "-j", "1", "-o", str(binary)],
                           cwd=ROOT, check=True)
        with binary.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        runs = collect(binary, args.gpu, args.repeat)
    adapters = {run["adapter"] for run in runs}
    require(len(adapters) == 1, "adapter changed during profiling")
    pooled = {label: summarize([n for run in runs for n in run["raw_ns"][label]]) for label in DISTRIBUTIONS}
    result = {"workload": WORKLOAD, "machine_id": args.machine_id,
              "system": [platform.system(), platform.release(), platform.machine(), platform.processor()],
              "execution": {"cpu_affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
                            "software_gpu_threads": os.environ.get("LP_NUM_THREADS") if args.gpu else None},
              "compiler": receipt, "source_commit": rev, "executable_sha256": digest,
              "mode": "offscreen-gpu-fenced" if args.gpu else "headless-radish-commit",
              "repeat": args.repeat, "adapter": next(iter(adapters)), "runs": runs, "pooled": pooled,
              "physical_input_to_screen_measured": False, "cold_os_launch_measured": False,
              "native_idle_event_queue_measured": False}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"mode": result["mode"], "adapter": result["adapter"], "pooled": pooled}, indent=2))
    if args.baseline:
        failures = compare(json.loads(args.baseline.read_text(encoding="utf-8")), result)
        if failures:
            raise SystemExit("\n".join(failures))


if __name__ == "__main__":
    main()
