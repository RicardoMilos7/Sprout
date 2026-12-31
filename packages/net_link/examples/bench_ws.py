#!/usr/bin/env python3
"""Measure only the server process of the 200-peer ws_fleet example on Linux."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time


def sample(pid):
    """Use kernel-reported high water RSS, thread count and CPU jiffies."""
    root = Path(f"/proc/{pid}")
    stat = (root / "stat").read_text().rsplit(")", 1)[1].split()
    status = dict(line.split(":", 1) for line in (root / "status").read_text().splitlines())
    return (
        int(status.get("VmHWM", "0 kB").split()[0]),
        int(stat[17]),  # num_threads (field 20)
        int(stat[11]) + int(stat[12]),  # utime + stime (fields 14 and 15)
        stat[0] == "Z",
    )


def run(exe, mode):
    with tempfile.TemporaryDirectory(prefix="sprout-ws-fleet-") as temp:
        folder = Path(temp)
        port, cert = folder / "port", folder / "cert.pem"
        server_out, client_out = folder / "server.txt", folder / "client.txt"
        suffix = [mode] if mode == "embedded" else []
        before = time.monotonic()
        client = None
        with server_out.open("wb") as server_log, client_out.open("wb") as client_log:
            server = subprocess.Popen([exe, "server", port, cert, *suffix], stdout=server_log, stderr=subprocess.STDOUT)
            peak_rss = peak_threads = cpu = 0
            try:
                while time.monotonic() - before < 48:
                    rss, threads, cpu, done = sample(server.pid)
                    peak_rss, peak_threads = max(peak_rss, rss), max(peak_threads, threads)
                    if done:
                        break
                    if client is None and port.exists() and port.read_text().isdigit():
                        client = subprocess.Popen([exe, "client", port, cert], stdout=client_log, stderr=subprocess.STDOUT)
                    if client is not None and client.poll() not in (0, None):
                        raise RuntimeError(f"{mode} client failed:\n{client_out.read_text()}\n{server_out.read_text()}")
                    time.sleep(0.01)
                if server.wait(timeout=1) != 0 or client is None or client.wait(timeout=3) != 0:
                    raise RuntimeError(f"{mode} sample failed:\n{server_out.read_text()}\n{client_out.read_text()}")
            finally:
                for process in (server, client):
                    if process is not None and process.poll() is None:
                        process.kill()
                        process.wait()
        server_log, client_log = server_out.read_text(), client_out.read_text()
        if "sent echoes=1600" not in server_log or "verified echoes=1600" not in client_log:
            raise RuntimeError(f"{mode} did not verify all 1600 echoes:\n{server_log}\n{client_log}")
        return {
            "mode": mode,
            "clients": 200,
            "verified_echoes": 1600,
            "server_cpu_ms": cpu * 1000 / os.sysconf("SC_CLK_TCK"),
            "server_peak_rss_kib": peak_rss,
            "server_peak_threads": peak_threads,
            "wall_ms": round((time.monotonic() - before) * 1000, 3),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path, help="built ws_fleet executable")
    parser.add_argument("--pairs", type=int, default=3)
    parser.add_argument("--reactor-only", action="store_true", help="skip the 400-thread baseline on small hosts")
    args = parser.parse_args()
    if not Path("/proc/self/status").is_file() or args.pairs < 1:
        parser.error("requires Linux procfs and at least one pair")
    for i in range(args.pairs):
        modes = ("reactor",) if args.reactor_only else ("embedded", "reactor")[:: (1 if i % 2 == 0 else -1)]
        for mode in modes:
            print(json.dumps(run(args.exe.resolve(), mode)), flush=True)


if __name__ == "__main__":
    main()
