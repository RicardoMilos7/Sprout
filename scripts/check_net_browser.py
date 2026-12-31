"""Run a real Wasm NetClient and native game Stage against one native authority.

    python scripts/check_net_browser.py SYSTEMS_BINARY WEB_DIST
The web distribution directory contains sprout.wasm, sprout.mjs, host.mjs,
verify.mjs and link.mjs. Node 22+ exercises browser-compatible WebSocket, not
physical browser rendering.
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    binary, dist = (Path(arg).resolve() for arg in sys.argv[1:])
    with tempfile.TemporaryDirectory(prefix="sprout-web-net-") as work:
        processes = []
        logs = {}
        try:
            def start(mode, command, **kw):
                log = Path(work, mode + ".log")
                logs[mode] = log
                with log.open("wb") as stream:
                    proc = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT, **kw)
                processes.append(proc)
                return proc
            server = start("serve", [binary, "serve", work])
            port_file = Path(work, "port")
            until = time.monotonic() + 8
            while not port_file.is_file() or not port_file.read_text().strip():
                if server.poll() is not None or time.monotonic() > until:
                    raise RuntimeError("authority did not publish its listener")
                time.sleep(0.02)
            udp = start("udp", [binary, "udp", work])
            env = dict(os.environ, NODE_EXTRA_CA_CERTS=str(Path(work, "trusted.pem")))
            web = start("wasm", ["node", dist / "verify.mjs", "wss://127.0.0.1:" + port_file.read_text() + "/"], env=env)
            for name, child in (("wasm", web), ("udp", udp), ("serve", server)):
                if child.wait(timeout=25) != 0:
                    raise RuntimeError(f"{name} exited with {child.returncode}")
            if "WASM SYSTEMS" not in logs["wasm"].read_text() or "SYSTEMS udp" not in logs["udp"].read_text():
                raise RuntimeError("missing independently produced receipts")
            if "AUTHORITY left=2 replies=2" not in logs["serve"].read_text():
                raise RuntimeError("authority did not verify both departures and replies")
            print("PASS: actual wasm32-browser NetClient and native UDP Stage played together")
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
