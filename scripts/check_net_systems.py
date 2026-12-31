"""Run an ordinary sprout_game over actual encrypted UDP and WSS.

    carrot build games/net-demo --example systems --locked -o systems
    python scripts/check_net_systems.py ./systems

Three independent native processes exercise the authority and two system-owned
clients. The deliberate admission delay must not stop either Stage. No services,
external accounts, installed certificates or emulator setup are needed.
"""

import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    binary = str(Path(sys.argv[1]).resolve())
    with tempfile.TemporaryDirectory(prefix="sprout-system-net-") as work:
        processes = []
        logs = {}
        try:
            def start(mode):
                log = Path(work, mode + ".log")
                logs[mode] = log
                with log.open("wb") as stream:
                    proc = subprocess.Popen([binary, mode, work], stdout=stream, stderr=subprocess.STDOUT)
                processes.append(proc)
                return proc

            server = start("serve")
            port = Path(work, "port")
            until = time.monotonic() + 8
            while not port.is_file() or not port.read_text().strip():
                if server.poll() is not None or time.monotonic() > until:
                    raise RuntimeError("authority did not publish an authenticated listener")
                time.sleep(0.02)

            udp = start("udp")
            web = start("wss")
            for name, child in (("udp", udp), ("wss", web), ("serve", server)):
                if child.wait(timeout=25) != 0:
                    raise RuntimeError(f"{name} exited with {child.returncode}")

            for mode in ("udp", "wss"):
                result = re.search(
                    rf"SYSTEMS {mode} frames=(\d+) waiting=(\d+) x=(\d+) peer=true pong=true rejected=true left=true",
                    logs[mode].read_text(),
                )
                if not result or int(result[2]) < 12 or int(result[3]) < 600:
                    raise RuntimeError(f"{mode}: no complete Stage systems receipt")
            if not re.search(r"AUTHORITY left=2 replies=2 x=[1-9]\d*", logs["serve"].read_text()):
                raise RuntimeError("authority did not observe both real clients")
            print("PASS: independent UDP and WSS game Systems joined, replicated, called and left")
        finally:
            for proc in processes:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
            for name, log in logs.items():
                print(name + ":")
                print(log.read_text(), end="")


if __name__ == "__main__":
    main()
