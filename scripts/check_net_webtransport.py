"""Actual Chromium HTTP/3 guest plus a native UDP Stage and Sprout authority.

Run: python scripts/check_net_webtransport.py SYSTEMS_BINARY WEB_DIST
     --provider /absolute/libcarrot_webtransport_provider.so --chromium CHROME

Requires Playwright, OpenSSL and an isolated NSS trust store on Linux. Only a
short-lived generated test leaf is pinned using standard browser WebTransport
certificate hashes. Never disable TLS verification or change personal trust.
"""
import argparse
import contextlib
import functools
import hashlib
import http.server
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
import threading
import time

from playwright.sync_api import sync_playwright


def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def trust_fixture(root):
    run("openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
        "-nodes", "-days", "2", "-subj", "/CN=Disposable Sprout WebTransport CA",
        "-addext", "basicConstraints=critical,CA:TRUE", "-addext", "keyUsage=critical,keyCertSign,cRLSign",
        "-keyout", "ca.key", "-out", "ca.pem", cwd=root)
    run("openssl", "req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
        "-nodes", "-subj", "/CN=localhost", "-keyout", "h3-key.pem", "-out", "leaf.csr", cwd=root)
    (root / "leaf.ext").write_text(
        "basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n"
        "extendedKeyUsage=serverAuth\nsubjectAltName=DNS:localhost,IP:127.0.0.1\n",
        encoding="ascii",
    )
    run("openssl", "x509", "-req", "-in", "leaf.csr", "-CA", "ca.pem", "-CAkey", "ca.key",
        "-CAcreateserial", "-days", "1", "-extfile", "leaf.ext", "-out", "h3-cert.pem", cwd=root)
    db = root / ".pki" / "nssdb"
    db.mkdir(parents=True)
    run("certutil", "-N", "--empty-password", "-d", f"sql:{db}")
    run("certutil", "-A", "-d", f"sql:{db}", "-n", "Disposable Sprout WebTransport CA",
        "-t", "C,,", "-i", str(root / "ca.pem"))
    der = subprocess.check_output(["openssl", "x509", "-in", str(root / "h3-cert.pem"), "-outform", "DER"])
    return list(hashlib.sha256(der).digest())


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


@contextlib.contextmanager
def origin(root, site):
    handler = functools.partial(Quiet, directory=site)
    service = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(root / "h3-cert.pem", root / "h3-key.pem")
    service.socket = ctx.wrap_socket(service.socket, server_side=True)
    thread = threading.Thread(target=service.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"https://localhost:{service.server_port}"
    finally:
        service.shutdown()
        thread.join()
        service.server_close()


REJECT = """async ({url, hash, ticket}) => {
  const {WebTransportLink} = await import('./link.mjs');
  const link = new WebTransportLink(url, ticket, 2500, {
    serverCertificateHashes:[{algorithm:'sha-256',value:new Uint8Array(hash)}]
  });
  const until=Date.now()+4000;
  try {
    while (link.state==='joining' && Date.now()<until)
      await new Promise(resolve=>setTimeout(resolve,20));
    return link.state==='failed' || link.state==='refused';
  } finally { link.close(); }
}"""

PLAY = """async ({url,hash}) => {
  const {playProof} = await import('./proof.mjs');
  return playProof(url, undefined, {
    serverCertificateHashes:[{algorithm:'sha-256',value:new Uint8Array(hash)}]
  });
}"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("dist", type=Path)
    parser.add_argument("--provider", required=True, type=Path)
    parser.add_argument("--chromium", required=True)
    args = parser.parse_args()
    binary, dist, provider = args.binary.resolve(), args.dist.resolve(), args.provider.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="sprout-webtransport-") as work:
        root = Path(work)
        os.chmod(root, 0o700)
        certificate_hash = trust_fixture(root)
        site = root / "site"
        site.mkdir()
        (site / "index.html").write_text("<!doctype html><meta charset=utf-8><title>Sprout WebTransport</title>")
        for name in ("sprout.wasm", "sprout.mjs", "host.mjs", "proof.mjs", "link.mjs"):
            shutil.copyfile(dist / name, site / name)
        children = {}
        try:
            def start(mode):
                with (root / (mode + ".log")).open("wb") as stream:
                    proc = subprocess.Popen([binary, mode, root], stdout=stream, stderr=subprocess.STDOUT)
                children[mode] = proc
                return proc
            with origin(root, site) as good, origin(root, site) as wrong:
                (root / "provider-path").write_text(str(provider))
                (root / "h3-origin").write_text(good)
                authority = start("serve-h3")
                port_file = root / "h3-port"
                until = time.monotonic() + 10
                while not port_file.is_file() or not (root / "port").is_file() or not port_file.read_text().strip():
                    if authority.poll() is not None or time.monotonic() > until:
                        raise AssertionError("authority did not publish both listener ports")
                    time.sleep(0.02)
                url = "https://localhost:" + port_file.read_text() + "/game"
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(
                        executable_path=args.chromium,
                        headless=True,
                        # Both test authorities bind IPv4 only. Fix loopback
                        # resolution (some hosts try ::1 first for QUIC);
                        # certificate verification and pinning remain intact.
                        args=["--disable-dev-shm-usage", "--no-proxy-server",
                              "--host-resolver-rules=MAP localhost 127.0.0.1"],
                        env={**os.environ, "HOME": work, "XDG_CONFIG_HOME": str(root / ".config"),
                             "XDG_CACHE_HOME": str(root / ".cache")},
                    )
                    page = browser.new_page(ignore_https_errors=False)
                    page.goto(good)
                    assert page.evaluate("isSecureContext")
                    wrong_hash = certificate_hash.copy()
                    wrong_hash[0] ^= 128
                    assert page.evaluate(REJECT, {"url": url, "hash": wrong_hash, "ticket": "ordinary-replication-demo"})
                    assert page.evaluate(REJECT, {"url": url, "hash": certificate_hash, "ticket": "invalid-ticket"})
                    cross = browser.new_page(ignore_https_errors=False)
                    cross.goto(wrong)
                    assert cross.evaluate(REJECT, {"url": url, "hash": certificate_hash, "ticket": "ordinary-replication-demo"})
                    cross.close()
                    print("PASS wrong certificate pin, ticket and origin refused", flush=True)
                    udp = start("udp")
                    result = page.evaluate(PLAY, {"url": url, "hash": certificate_hash})
                    print(result, flush=True)
                    assert result.startswith("WASM SYSTEMS")
                    # Give the admitted stream its bounded close/FIN handshake
                    # before destroying the browser's page.
                    assert udp.wait(timeout=25) == 0
                    assert authority.wait(timeout=25) == 0
                    browser.close()
            assert "SYSTEMS udp" in (root / "udp.log").read_text()
            assert "AUTHORITY left=2 replies=2" in (root / "serve-h3.log").read_text()
            print("PASS actual Chromium WebTransport Wasm NetClient and native UDP Stage on one authority")
        finally:
            for proc in children.values():
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
            for mode in children:
                print(mode + ":")
                print((root / (mode + ".log")).read_text(), end="")


if __name__ == "__main__":
    main()
