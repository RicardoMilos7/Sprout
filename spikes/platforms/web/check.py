#!/usr/bin/env python3
"""Build a distributable page or exercise its actual WebGPU/Web Audio in Chrome."""
from argparse import ArgumentParser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import time
from threading import Event, Thread

HERE = Path(__file__).resolve().parent


def build(dest, compiler, release):
    dest.mkdir(parents=True, exist_ok=True)
    subprocess.run([compiler, "build", str(HERE), "--target", "wasm32-browser",
                    *(["--release"] if release else []), "-o", str(dest / "triangle.wasm")], check=True)
    for artifact in ("host.mjs", "index.html"):
        shutil.copyfile(HERE / artifact, dest / artifact)


def browser_check(dest, browser, container, tmp, *, verifier=None, need_gpu=True):
    """Run a local ES-module verifier in an isolated real browser profile."""
    shutil.copyfile(verifier or HERE / "verify.mjs", dest / "verify.mjs")
    live_audio = verifier is None
    if live_audio:
        shutil.copyfile(HERE / "live-meter.mjs", dest / "live-meter.mjs")
    token = "/result-" + secrets.token_hex(16)
    page = f"""<meta charset=utf-8><title>Sprout browser gate</title><script type=module>
      let answer; try {{const t = await import('./verify.mjs'); answer = {{ok:true,text:await t.verify()}};}}
      catch (error) {{answer = {{ok:false,text:String(error.stack || error)}};}}
      await fetch('{token}',{{method:'POST',body:JSON.stringify(answer)}});</script>"""
    (dest / "check.html").write_text(page, encoding="utf-8")
    done = Event()
    result = []

    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if self.path != token or not 1 <= size <= 8192:
                    self.send_error(400)
                    return
                result.append(json.loads(self.rfile.read(size)))
                self.send_response(204)
                self.end_headers()
                done.set()
            except (ValueError, UnicodeError):
                self.send_error(400)

    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=dest)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        gpu = ["--use-angle=swiftshader", "--use-vulkan=swiftshader", "--enable-features=Vulkan",
               "--enable-unsafe-webgpu", "--enable-unsafe-swiftshader"] if need_gpu else []
        profile = tmp / "profile"
        address = f"http://127.0.0.1:{server.server_port}/check.html"
        control = ["--remote-debugging-address=127.0.0.1", "--remote-debugging-port=0"] if live_audio else []
        cmd = [browser, "--headless", "--no-first-run", "--disable-background-networking", "--no-proxy-server",
               "--user-data-dir=" + str(profile), *gpu, *control,
               *(["--no-sandbox"] if container else []), address]
        # The temporary page and the Carrot scene are local trusted test inputs.
        with (tmp / "browser.log").open("w+") as log:
            proc = subprocess.Popen(cmd, stdout=log, stderr=log)
            driver = None
            try:
                if live_audio:
                    driver = subprocess.Popen(["node", str(HERE / "input-driver.mjs"), str(profile), address],
                                              stdout=log, stderr=log)
                deadline = time.monotonic() + 45
                while not done.wait(timeout=0.25):
                    code = proc.poll()
                    driver_code = driver.poll() if driver else None
                    if code is not None or driver_code not in (0, None) or time.monotonic() >= deadline:
                        log.seek(0)
                        cause = f"browser exited {code}" if code is not None else f"trusted input driver exited {driver_code}" if driver_code not in (0, None) else "browser timed out"
                        raise RuntimeError(f"{cause} without a test result: " + log.read()[-2000:])
                if result[0].get("ok") is not True:
                    raise RuntimeError(result[0].get("text", "invalid browser result"))
                print(result[0]["text"])
            finally:
                if driver is not None:
                    driver.terminate()
                    try: driver.wait(5)
                    except subprocess.TimeoutExpired: driver.kill(); driver.wait()
                proc.terminate()
                try:
                    proc.wait(5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                server.shutdown()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--carrot", default=os.environ.get("CARROT", "carrot"))
    parser.add_argument("--release", action="store_true")
    parser.add_argument("--out", type=Path, help="write the standalone runnable website here")
    parser.add_argument("--chromium", help="run the strictly-required real browser check on a temporary origin")
    parser.add_argument("--isolated-container", action="store_true", help="test ONLY: disable Chrome sandbox for a disposable trusted container that disallows nested user namespaces")
    args = parser.parse_args()
    if not args.out and not args.chromium:
        parser.error("specify --out, --chromium, or both")
    if args.isolated_container and not args.chromium:
        parser.error("--isolated-container only applies to --chromium")
    with tempfile.TemporaryDirectory(prefix="sprout-web-") as root:
        tmp = Path(root)
        dest = args.out.resolve() if args.out else tmp / "www"
        build(dest, args.carrot, args.release)
        if args.chromium:
            # Never serve unrelated files in a caller-supplied output directory.
            check = tmp / "testsite"
            check.mkdir()
            for f in ("triangle.mjs", "triangle.wasm", "host.mjs"):
                shutil.copyfile(dest / f, check / f)
            browser_check(check, args.chromium, args.isolated_container, tmp)

if __name__ == "__main__":
    main()
