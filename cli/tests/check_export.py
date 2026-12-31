#!/usr/bin/env python3
"""Real new CLI exports of original Pong and browser GPU sprite sample.

Checks ZIP entry SHA/permissions, runs extracted native package and optionally
the actual extracted browser Wasm/glue/host under the existing pixel oracle.
No application source is changed; generated test assets/output are removed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid
import zipfile

ap=argparse.ArgumentParser()
ap.add_argument("sprout")
ap.add_argument("--chromium")
ap.add_argument("--isolated-container",action="store_true")
ap.add_argument("--linux-arm64-emulator", type=Path, help="optional qemu-aarch64-static for a real cross-export replay")
ap.add_argument("--linux-arm64-sysroot", type=Path, help="guest loader prefix, containing lib/ld-linux-aarch64.so.1")
ap.add_argument("--linux-arm64-wgpu", type=Path, help="optional ARM64 libwgpu_native.so for a real cross-export scene package")
ap.add_argument("--linux-arm64-run-scene",action="store_true",help="require the cross-exported scene package to run under QEMU")
a=ap.parse_args()
if bool(a.linux_arm64_emulator) != bool(a.linux_arm64_sysroot):
    ap.error("--linux-arm64-emulator and --linux-arm64-sysroot must be supplied together")
EXE=str(Path(a.sprout).resolve())
REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/"scripts"))
from check_game_export import TARGET_IMAGES, native_sidecar, target_image_matches

def command(root,args,success=True,timeout=300,env=None):
    proc=subprocess.run([EXE,*args,"--json","--project-root",str(root)],capture_output=True,timeout=timeout,env=env)
    try: data=json.loads(proc.stdout)
    except Exception: raise AssertionError((proc.returncode,proc.stdout,proc.stderr.decode(errors="replace")[-2000:])) from None
    assert (proc.returncode==0)==success,(data,proc.stderr.decode(errors="replace")[-2000:])
    if not success: assert data["code"] and data["location"] and data["suggestion"]
    return data

def verify_zip(root, filename, receipt, extract_dir):
    path=root/filename
    raw=path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==receipt["sha256"]
    assert len(raw)==receipt["bytes"] and receipt["format"]=="zip"
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        assert len(names)==receipt["files"] and names==sorted(names)
        assert all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in names)
        assert z.testzip() is None
        assert z.read("licenses/Sprout-MIT.txt") == (REPO/"LICENSE").read_bytes()
        m=json.loads(z.read("sprout-export.json"))
        assert m["entry"]==receipt["entry"] and m["target"]==receipt["target"] and m["profile"]=="release"
        assert set(names)=={d["path"] for d in m["files"]}|{"sprout-export.json"}
        native_target=m["target"] in TARGET_IMAGES
        if native_target:
            assert target_image_matches(z.read(m["entry"]),m["target"]),(m["entry"],m["target"])
        for row in m["files"]:
            content=z.read(row["path"])
            assert len(content)==row["bytes"] and hashlib.sha256(content).hexdigest()==row["sha256"]
            if native_target and native_sidecar(row["path"]):
                assert target_image_matches(content,m["target"],library=True),(row["path"],m["target"])
            info=z.getinfo(row["path"])
            assert stat.S_IMODE(info.external_attr>>16)==row["mode"]
        z.extractall(extract_dir)
        for row in m["files"]:
            if os.name!="nt": (extract_dir/row["path"]).chmod(row["mode"])
    return m,raw

def no_staging(root):
    assert not list(root.glob(".sprout-export-*")) and not list(root.glob(".sprout-staging-*"))

tag=uuid.uuid4().hex[:12]
native=REPO/"games/pong"
browser=REPO/"games/sprites-web"
arcade=REPO/"games/pong/web"
# Paths are unique and owned by this test, so cleanup cannot remove a real
# user's source or existing package.
asset_dir=native/f".probe-assets-{tag}"
asset_dir.mkdir()
pack_name=f"probe-assets-{tag}.spk"
native_zip=f"probe-desktop-{tag}.zip"
cross_zip=f"probe-arm64-{tag}.zip"
web_zip=f"probe-web-{tag}.zip"
arcade_zip=f"probe-arcade-{tag}.zip"
try:
    palette=REPO/"games/pong-desktop/src/art/court.srg"
    # An asset notice remains separate and retains its exact author-specified bytes.
    asset_notice=asset_dir/"CREDITS.txt"
    asset_notice.write_bytes(b"Example game art notice; not the Sprout engine license.\n")
    shutil.copyfile(palette,asset_dir/"court.srg")
    shutil.copyfile(str(palette)+".sproutmeta",asset_dir/"court.srg.sproutmeta")
    imp=command(native,["import","--output",pack_name,f"{asset_dir.name}/court.srg"])
    assert imp["assets"]==1
    pack_bytes=(native/pack_name).read_bytes()
    # Real project compile, not a fixture binary copied into the archive.
    native_receipt=command(native,["export","desktop","--output",native_zip,"--asset-pack",pack_name,"--file","README.md","--file",f"{asset_dir.name}/CREDITS.txt"])
    with tempfile.TemporaryDirectory() as temp:
        dest=Path(temp)
        m,original=verify_zip(native,native_zip,native_receipt,dest)
        entry=dest/m["entry"]
        p=subprocess.run([str(entry)],cwd=dest,capture_output=True,timeout=20)
        assert p.returncode==0 and b"tick=487 score=3:1" in p.stdout, (p.returncode,p.stdout,p.stderr)
        assert (dest/pack_name).read_bytes()==pack_bytes
        assert (dest/asset_dir.name/"CREDITS.txt").read_bytes()==asset_notice.read_bytes()
        check=command(native,["export","desktop","--output",native_zip],success=False)
        assert check["code"]=="output_exists" and (native/native_zip).read_bytes()==original
        # Pass actual native machine code to the browser linker, rather than a
        # fabricated header. The compiler identifies the incompatible object,
        # and a JSON-only caller still learns how to rebuild it correctly.
        with tempfile.TemporaryDirectory() as work:
            bad=Path(work); (bad/"src").mkdir()
            (bad/"src/main.ct").write_text("fn main() {}\n")
            (bad/"index.html").write_text("<html lang=en></html>")
            (bad/"carrot.toml").write_text('[package]\nname = "native_input"\nversion = "0.1.0"\nedition = "2027"\n[target.browser.link]\nlibs = ["./foreign.o"]\n')
            shutil.copyfile(entry,bad/"foreign.o")
            completed=subprocess.run(["carrot","fetch",str(bad),"--offline"],capture_output=True,timeout=60)
            assert completed.returncode==0,completed.stderr
            failure=command(bad,["export","web","--output","bad.zip"],success=False)
            assert failure["code"]=="export_build" and "[target.browser.link].libs" in failure["suggestion"],failure
            assert not (bad/"bad.zip").exists()
            no_staging(bad)
        print("Native exported Pong ran exact 487-tick score 3:1")
    other_target = ("x86_64-unknown-linux-gnu" if native_receipt["target"] == "aarch64-unknown-linux-gnu"
                    else "aarch64-unknown-linux-gnu")
    for project in (REPO / "games/hop-demo", REPO / "games/room-demo"):
        plan = command(project, ["export", other_target, "--list-media"])
        assert plan["files"] and not plan["omitted_media"], plan
        assert not (project / f"blocked-{tag}.zip").exists()
        refused = command(project, ["export", "x86_64-apple-darwin", "--output", f"blocked-{tag}.zip"], success=False)
        assert refused["code"] == "unsupported" and "supported" in refused["message"].lower(), refused
        no_staging(project)
    if a.linux_arm64_emulator:
        arm = command(native, ["export", "aarch64-unknown-linux-gnu", "--output", cross_zip])
        assert arm["target"] == "aarch64-unknown-linux-gnu", arm
        with tempfile.TemporaryDirectory() as work:
            dest = Path(work)
            bundle, raw = verify_zip(native, cross_zip, arm, dest)
            entry = dest / bundle["entry"]
            with entry.open("rb") as elf:
                assert elf.read(20)[18:20] == b"\xb7\x00", "not an ARM64 ELF executable"
            played = subprocess.run(
                [str(a.linux_arm64_emulator.resolve()), "-L", str(a.linux_arm64_sysroot.resolve()), str(entry)],
                cwd=dest, capture_output=True, timeout=30, env={"PATH": os.defpath},
            )
            assert played.returncode == 0 and b"tick=487 score=3:1" in played.stdout, played
            print(f"ARM64 desktop export: {len(raw)} bytes, replayed 487 ticks/3:1 under QEMU user mode")
    scene_wgpu = a.linux_arm64_wgpu
    if scene_wgpu is None:
        set_wgpu = os.environ.get("CARROT_WGPU_LIBRARY_AARCH64_UNKNOWN_LINUX_GNU")
        if set_wgpu:
            scene_wgpu = Path(set_wgpu)
    if a.linux_arm64_emulator and other_target == "aarch64-unknown-linux-gnu" and scene_wgpu:
        with tempfile.TemporaryDirectory() as work:
            tmp = Path(work)
            scene = tmp / "scene-project"
            shutil.copytree(REPO / "games/screens-demo", scene,
                            ignore=shutil.ignore_patterns("src", "src-browser", "web", "index.html",
                                                          "sprout.web.json", "carrot.toml", "README.md"))
            scene_zip = f"probe-scene-arm64-{tag}.zip"
            env = os.environ.copy()
            target_wgpu = str(scene_wgpu.resolve())
            env["CARROT_WGPU_LIBRARY_AARCH64_UNKNOWN_LINUX_GNU"] = target_wgpu
            env["CARROT_WGPU_LIBRARY"] = target_wgpu
            scene_receipt = command(scene, ["export", "aarch64-unknown-linux-gnu",
                                           "--output", scene_zip, "--engine", str(REPO)], timeout=1500, env=env)
            assert scene_receipt["target"] == "aarch64-unknown-linux-gnu", scene_receipt
            extract = tmp / "extract"
            bundle, raw = verify_zip(scene, scene_zip, scene_receipt, extract)
            entry = extract / bundle["entry"]
            with entry.open("rb") as elf:
                assert elf.read(20)[18:20] == b"\xb7\x00", "scene entry is not ARM64 ELF"
            assert any(native_sidecar(row["path"]) for row in bundle["files"]), bundle
            if a.linux_arm64_run_scene:
                command_run = [str(a.linux_arm64_emulator.resolve()), "-L", str(a.linux_arm64_sysroot.resolve()),
                               str(entry), "--frames", "5", "--software"]
                if not os.environ.get("DISPLAY") and shutil.which("xvfb-run"):
                    command_run = ["xvfb-run", "-a", "-s", "-screen 0 1280x720x24 -nolisten tcp", *command_run]
                elif not os.environ.get("DISPLAY"):
                    raise AssertionError("--linux-arm64-run-scene needs DISPLAY or xvfb-run")
                run_env = {k: os.environ[k] for k in ("HOME", "TMPDIR", "LANG", "DISPLAY", "XAUTHORITY",
                                                       "XDG_RUNTIME_DIR") if k in os.environ}
                run_env["PATH"] = os.defpath
                ran = subprocess.run(command_run, cwd=extract, capture_output=True, timeout=120,
                                     env=run_env)
                assert ran.returncode == 0 and b"frames," in ran.stdout, (ran.stdout[-3000:], ran.stderr[-3000:])
                print(f"ARM64 Studio scene export: {len(raw)} bytes, ran 5 frames under QEMU user mode")
            else:
                print(f"ARM64 Studio scene export: {len(raw)} bytes, manifest/target/native headers verified")
    denied=command(native,["export","android","--output",f"blocked-{tag}.apk"],success=False)
    assert denied["code"]=="mobile_export" and not (native/f"blocked-{tag}.apk").exists()
    denied=command(native,["export","desktop","--output",f"unsafe-{tag}.zip","--file","../outside"],success=False)
    assert denied["code"]=="path_containment" and not (native/f"unsafe-{tag}.zip").exists()
    no_staging(native)

    for project,opts,code in [
        (REPO/"games/hop-demo", [], "web_scene_runtime"),
        (REPO/"games/room-demo", [], "web_scene_runtime"),
        (native, [], "web_host"),
        (browser, ["--engine", str(native)], "export_engine"),
    ]:
        denied=command(project,["export","web","--output",f"blocked-{tag}.zip",*opts],success=False)
        assert denied["code"]==code,(denied,code)
        assert not (project/f"blocked-{tag}.zip").exists()
        no_staging(project)
    web_receipt=command(browser,["export","web","--output",web_zip,"--engine",str(REPO),"--file","verify.mjs"])
    with tempfile.TemporaryDirectory() as temp:
        tmp=Path(temp); dest=tmp/"site"; dest.mkdir()
        m,raw=verify_zip(browser,web_zip,web_receipt,dest)
        assert m["entry"]=="index.html" and m["target"]=="wasm32-browser"
        assert (dest/"sprout.wasm").read_bytes()[:8]==b"\x00asm\x01\x00\x00\x00"
        assert (dest/"index.html").read_bytes()==(browser/"index.html").read_bytes()
        assert (dest/"verify.mjs").read_bytes()==(browser/"verify.mjs").read_bytes()
        assert "instantiate" in (dest/"sprout.mjs").read_text()
        print("Browser archive contains original host/GLUE/Wasm with exact integrity")
        if a.chromium:
            # Exercise exported verifier bytes, not a replacement original.
            verifier=tmp/"exported-verifier.mjs"
            verifier.write_bytes((dest/"verify.mjs").read_bytes())
            browser_check=runpy.run_path(str(REPO/"spikes/platforms/web/check.py"))["browser_check"]
            browser_check(dest,a.chromium,a.isolated_container,tmp,verifier=verifier,need_gpu=True)
        else:
            print("Real browser execution not requested; archive structure only")
    no_staging(browser)

    # Real external-style bundle: the verification module is NOT a game asset.
    # Inject it only into the isolated extracted copy and serve the original
    # game code, glue, host and HTML from the exported tree.
    arcade_receipt=command(arcade,["export","web","--output",arcade_zip,"--file","host.mjs"])
    with tempfile.TemporaryDirectory() as temp:
        tmp=Path(temp); dest=tmp/"site"; dest.mkdir()
        _,raw=verify_zip(arcade,arcade_zip,arcade_receipt,dest)
        assert not (dest/"verify.mjs").exists()
        assert (dest/"host.mjs").read_bytes()==(arcade/"host.mjs").read_bytes()
        print(f"Playable Pong archive: {len(raw)} bytes; Wasm {(dest/'sprout.wasm').stat().st_size} bytes; glue {(dest/'sprout.mjs').stat().st_size} bytes", flush=True)
        if a.chromium:
            runpy.run_path(str(REPO/"spikes/platforms/web/check.py"))["browser_check"](
                dest,a.chromium,a.isolated_container,tmp,verifier=arcade/"verify.mjs",need_gpu=False)
    no_staging(arcade)
finally:
    for root,name in [(native,pack_name),(native,native_zip),(native,cross_zip),(browser,web_zip),(arcade,arcade_zip)]:
        path=root/name
        if path.exists(): path.unlink()
    shutil.rmtree(asset_dir)
print("Actual native + web export, SHA/permissions, freshness and scope guards passed")
