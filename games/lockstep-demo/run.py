#!/usr/bin/env python3
"""Run the actual encrypted loopback join, independent replay, and mismatch oracle."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time


def verify(binary):
    with tempfile.TemporaryDirectory(prefix="sprout-lockstep-") as temp:
        folder = Path(temp)
        host = subprocess.Popen([binary, "serve", folder], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            cutoff = time.monotonic() + 8
            port = folder / "port"
            while not (port.exists() and port.read_text().isdigit()):
                if host.poll() is not None or time.monotonic() >= cutoff:
                    raise RuntimeError("authority did not publish its local port")
                time.sleep(0.02)
            peer_result = subprocess.run([binary, "join", folder], timeout=45,
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            print(peer_result.stdout.rstrip())
            if peer_result.returncode != 0 or "lost previous connection at turn 12" not in peer_result.stdout or "count=2" not in peer_result.stdout:
                raise RuntimeError("peer did not discard and restore its Stage on a new authenticated connection")
            output, _ = host.communicate(timeout=10)
            print(output.rstrip())
            if host.returncode != 0 or "authenticated replacement seat at turn 12" not in output or "rejoined=1" not in output:
                raise RuntimeError("authority did not bind the replacement seat")
            subprocess.run([binary, "replay", folder], check=True, timeout=10)
            subprocess.run([binary, "compare", folder], check=True, timeout=10)

            trace = json.loads((folder / "host.json").read_text())
            county = {
                row["field"]: int(row["value"])
                for row in trace["fields"]
                if row["entity"] == 42 and row["component"] == "County" and row["field"]
            }
            grain, ledger = 5, 0
            for tick in range(1, 25):
                for amount in (tick % 17, (tick * 5 + 2) % 19):
                    grain += amount
                    ledger = (ledger * 37 + amount + tick) % (1 << 64)
            if county != {"grain": grain, "ledger": ledger}:
                raise RuntimeError(f"agreed trace did not implement ordered inputs: {county}")

            peer = folder / "peer.json"
            mismatch = json.loads(peer.read_text())
            for row in mismatch["fields"]:
                if row["entity"] == 42 and row["component"] == "County" and row["field"] == "grain":
                    row["value"] = str(int(row["value"]) + 1)
                    break
            else:
                raise RuntimeError("peer trace does not contain its authoritative ledger field")
            peer.write_text(json.dumps(mismatch))
            bad = subprocess.run([binary, "compare", folder], capture_output=True, text=True, timeout=10)
            if bad.returncode == 0 or "tick 24 entity 42 County.grain" not in bad.stdout + bad.stderr:
                raise RuntimeError(f"mismatch diagnostic did not name the intended field: {bad.stdout}\n{bad.stderr}")
            print("intentional divergence correctly identified: tick 24 entity 42 County.grain")
        finally:
            if host.poll() is None:
                host.kill()
                host.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path, help="built sprout_lockstep_demo executable")
    verify(parser.parse_args().binary.resolve())


if __name__ == "__main__":
    main()
