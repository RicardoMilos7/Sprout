"""Check a build of games/net-demo over real sockets, without a window.

    python scripts/check_net_demo.py BIN

Two scripted players and a server on a bad network, and a client that uses
nothing but what a browser has (needs Node 22 or newer).
"""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def browser_way(binary, folder):
    server = subprocess.Popen([binary, "serve", "--local"], cwd=folder, stdout=subprocess.DEVNULL)
    try:
        certificate = Path(folder, "net-demo-cert.pem")
        for _ in range(100):
            if certificate.is_file() or server.poll() is not None:
                break
            time.sleep(0.1)
        time.sleep(0.5)
        script = ROOT / "packages/net_link/tests/browser_client.mjs"
        env = dict(os.environ, NODE_EXTRA_CA_CERTS=str(certificate))
        return subprocess.run(["node", str(script), "wss://127.0.0.1:7777/"], env=env, timeout=30).returncode
    finally:
        server.kill()
        server.wait()


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    binary = str(Path(sys.argv[1]).resolve())
    with tempfile.TemporaryDirectory() as folder:
        match = subprocess.Popen([binary, "check"], cwd=folder)
        try:
            browser = browser_way(binary, folder)
            played = match.wait(timeout=90)
        finally:
            if match.poll() is None:
                match.kill()
                match.wait()
    if browser or played:
        sys.exit("FAIL: match exit code %s, browser client exit code %s" % (played, browser))


if __name__ == "__main__":
    main()
