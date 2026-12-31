"""Run a real Wasm NetClient and native game Stage against one native authority.

    python scripts/check_net_browser.py SYSTEMS_BINARY WEB_DIST
    python scripts/check_net_browser.py SYSTEMS_BINARY WEB_DIST --chromium CHROME
WEB_DIST contains sprout.wasm, sprout.mjs, host.mjs, proof.mjs, verify.mjs and
link.mjs. Node 22+ exercises browser-compatible WebSocket. The optional Chrome
run uses an isolated profile with only the temporary server's certificate
trusted. It requires certutil (libnss3-tools on Linux), and never disables TLS
certificate checks or the browser sandbox.
"""
import argparse
import contextlib
import json
import os
import runpy
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify_chrome(chrome, folder, dist, url, cert):
    # Reuse the repository's existing strict browser runner and its bound
    # local-only result channel. Import the fixture's public certificate into a
    # disposable NSS database, not the developer's personal trust settings.
    home = folder / "chrome-home"
    db = home / ".pki" / "nssdb"
    db.mkdir(parents=True)
    subprocess.run(["certutil", "-N", "--empty-password", "-d", "sql:" + str(db)], check=True)
    subprocess.run(["certutil", "-A", "-d", "sql:" + str(db), "-n", "Sprout test authority",
                    "-t", "C,,", "-i", str(cert)], check=True)
    subprocess.run(["certutil", "-A", "-d", "sql:" + str(db), "-n", "Sprout test leaf",
                    "-t", ",,", "-i", str(cert.with_name("leaf.pem"))], check=True)
    subprocess.run(["certutil", "-V", "-d", "sql:" + str(db), "-n", "Sprout test leaf", "-u", "V"], check=True)
    site = folder / "site"
    site.mkdir()
    for name in ("sprout.wasm", "sprout.mjs", "host.mjs", "proof.mjs", "link.mjs"):
        shutil.copyfile(dist / name, site / name)
    oracle = folder / "oracle.mjs"
    oracle.write_text("import {playProof} from './proof.mjs';\n"
                      f"export async function verify() {{return playProof({json.dumps(url)});}}\n")
    browser = runpy.run_path(str(ROOT / "spikes/platforms/web/check.py"))["browser_check"]
    changed = {"HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config"), "XDG_CACHE_HOME": str(home / ".cache")}
    old = {key: os.environ.get(key) for key in changed}
    os.environ.update(changed)
    try:
        browser(site, chrome, False, folder, verifier=oracle, need_gpu=False)
    finally:
        for key, original in old.items():
            if original is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = original


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("dist", type=Path)
    parser.add_argument("--chromium", help="run the actual browser instead of Node")
    args = parser.parse_args()
    binary, dist = args.binary.resolve(), args.dist.resolve()
    with tempfile.TemporaryDirectory(prefix="sprout-web-net-") as work:
        folder = Path(work)
        processes = []
        logs = {}
        try:
            def start(mode, command, **kw):
                log = folder / (mode + ".log")
                logs[mode] = log
                with log.open("wb") as stream:
                    proc = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT, **kw)
                processes.append(proc)
                return proc
            server = start("serve", [binary, "serve", work])
            port_file = folder / "port"
            until = time.monotonic() + 8
            while not port_file.is_file() or not port_file.read_text().strip():
                if server.poll() is not None or time.monotonic() > until:
                    raise RuntimeError("authority did not publish its listener")
                time.sleep(0.02)
            udp = start("udp", [binary, "udp", work])
            cert = folder / "trusted.pem"
            url = "wss://127.0.0.1:" + port_file.read_text() + "/"
            if args.chromium:
                logs["wasm"] = folder / "wasm.log"
                with logs["wasm"].open("w") as stream, contextlib.redirect_stdout(stream):
                    verify_chrome(args.chromium, folder, dist, url, cert)
            else:
                env = dict(os.environ, NODE_EXTRA_CA_CERTS=str(cert))
                web = start("wasm", ["node", dist / "verify.mjs", url], env=env)
                if web.wait(timeout=25) != 0:
                    raise RuntimeError(f"wasm exited with {web.returncode}")
            for name, child in (("udp", udp), ("serve", server)):
                if child.wait(timeout=25) != 0:
                    raise RuntimeError(f"{name} exited with {child.returncode}")
            if "WASM SYSTEMS" not in logs["wasm"].read_text() or "SYSTEMS udp" not in logs["udp"].read_text():
                raise RuntimeError("missing independently produced receipts")
            if "AUTHORITY left=2 replies=2" not in logs["serve"].read_text():
                raise RuntimeError("authority did not verify both departures and replies")
            print("PASS: actual wasm32-browser NetClient and native UDP Stage played together"
                  + (" in Chromium" if args.chromium else " in Node"))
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
