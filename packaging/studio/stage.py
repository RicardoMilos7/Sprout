#!/usr/bin/env python3
"""Assemble an offline Sprout Studio SDK from tracked sources and verified inputs.

This never tags, publishes, signs, installs or modifies a user's project. The
native packaging step consumes a fresh directory, not the developer checkout.
"""
import argparse
import json
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import subprocess as sp
import sys
import tempfile
import tomllib

from archives import PORTABLE_ENGINE, finalize
from notices import first_party
import windows_runtime
import dxc
import draco

ROOT = Path(__file__).resolve().parents[2]
PLATFORMS = {"linux-x64": ("linux", "x86_64", "libwgpu_native.so"),
             "macos-arm64": ("darwin", "arm64", "libwgpu_native.dylib"),
             "windows-x64": ("win32", "amd64", "wgpu_native.dll")}
READERS = {"linux-x64": "libaccesskit-0.24.0.so", "macos-arm64": "libaccesskit-0.24.0.dylib",
           "windows-x64": "accesskit-0.24.0.dll"}
# The tagged tree, not filesystem globs: caches, recovery data, credentials and
# untracked game projects are never collected from a build machine.
ENGINE = ["carrot.toml", "carrot.lock", "toolchain/carrot.json", "toolchain/accesskit.json", "packages", "cli", "games", "editor",
          "spikes", "cmake", "docs", "skills", "README.md", "ENGINE.md", "LICENSE", "LICENSES", "NOTICE", "packaging/studio/notices"]


def version(text):
    # One portable public asset identity: build metadata is intentionally
    # excluded; different labels must not describe a tied SemVer release.
    m = re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:-([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*))?", text, re.ASCII)
    if len(text)>127 or not m or (m.group(1) and any(
            x.isdigit() and len(x)>1 and x.startswith('0') for x in m.group(1).split('.'))):
        raise ValueError(f"invalid release version: {text!r}")
    return text


def git(root, *args):
    return sp.check_output(["git", "-C", root, *args])


def checked_copy(src, dest, executable=False):
    if not src.is_file() or src.is_symlink():
        raise ValueError(f"expected regular release input: {src}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        raise ValueError(f"duplicate release path: {dest}")
    shutil.copyfile(src, dest)
    dest.chmod(0o755 if executable else 0o644)


def tracked(root, dest, roots, strip=None, *, revision="HEAD"):
    """Use Git's committed blobs, even if a local tracked file has changed."""
    entries = git(root, "ls-tree", "-rz", revision, "--", *roots).split(b"\0")
    # One cat-file subprocess, not a new process for every source file.
    with sp.Popen(["git", "-C", root, "cat-file", "--batch"], stdin=sp.PIPE, stdout=sp.PIPE) as blobs:
        try:
            for entry in filter(None, entries):
                meta, name = entry.split(b"\t", 1)
                mode, kind, oid = meta.split()
                path = PurePosixPath(name.decode("utf-8"))
                if kind != b"blob" or mode not in (b"100644", b"100755") or path.is_absolute() or '..' in path.parts or '\\' in str(path):
                    raise ValueError(f"unsupported tracked release entry {path}")
                path = path.relative_to(strip) if strip else path
                target = dest.joinpath(*path.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                blobs.stdin.write(oid + b"\n"); blobs.stdin.flush()
                result = blobs.stdout.readline().split()
                if len(result) != 3 or result[:2] != [oid, b"blob"]:
                    raise RuntimeError(f"unexpected git blob for {path}")
                with target.open("xb") as out:
                    left = int(result[2])
                    while left:
                        part = blobs.stdout.read(min(left, 1024 * 1024))
                        if not part:
                            raise RuntimeError(f"truncated git blob for {path}")
                        out.write(part); left -= len(part)
                if blobs.stdout.read(1) != b"\n":
                    raise RuntimeError("invalid git batch delimiter")
                target.chmod(0o755 if mode == b"100755" else 0o644)
        finally:
            blobs.stdin.close()
            if blobs.poll() is None and sys.exc_info()[0]:
                blobs.terminate()
        if blobs.wait() != 0:
            raise RuntimeError("git failed to read source blobs")


def receipt(compiler, pin):
    lines = sp.check_output([compiler, "--version"], text=True).splitlines()
    fields = dict(line.split(": ", 1) for line in lines[1:] if ": " in line)
    rev = fields.get("commit", "")
    if not lines or lines[0] != "carrot " + pin["version"] or not re.fullmatch(r"[0-9a-f]{12,40}", rev) or not pin["commit"].startswith(rev) or not fields.get("llvm", "").startswith(pin["llvm_series"] + "."):
        raise ValueError("compiler does not match the engine pin: " + repr(lines))
    return fields


def stage(args, native_env=None):
    family, arch, graphics = PLATFORMS[args.platform]
    actual = platform.machine().lower()
    if actual == 'aarch64': actual = 'arm64'
    if actual == 'x86_64' and sys.platform == 'win32': actual = 'amd64'
    if family != sys.platform or arch != actual:
        raise ValueError("stage on the matching native OS/architecture")
    release = version(args.version)
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(f"will not overwrite {args.output}")
    root = args.engine.resolve(); carrot = args.carrot_source.resolve()
    # Resolve both heads once. Even when a developer advances the checkout
    # while staging, the manifest, bytes and installed receipt name one tree.
    engine_rev = git(root, "rev-parse", "HEAD^{commit}").decode().strip()
    compiler_rev = git(carrot, "rev-parse", "HEAD^{commit}").decode().strip()
    pin = json.loads(git(root, "show", f"{engine_rev}:toolchain/carrot.json"))
    if compiler_rev != pin['commit']:
        raise ValueError("official packages must come from the compiler pin")
    manifest = tomllib.loads(git(root, "show", f"{engine_rev}:editor/desktop/carrot.toml").decode())
    if manifest['package']['version'] != release:
        raise ValueError("release version must match Studio's package version")
    details = receipt(args.compiler, pin)
    dxc_dir = getattr(args, "dxc_redist", None)
    if dxc_dir is not None and family != "win32":
        raise ValueError("DXC redistribution applies only to a Windows SDK")
    if args.graphics.name != graphics: raise ValueError(f"expected {graphics}")
    if args.reader.name != READERS[args.platform]: raise ValueError(f"expected {READERS[args.platform]}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent, prefix='.sprout-stage-') as scratch:
        out = Path(scratch) / 'payload'; out.mkdir()
        tracked(root, out, ENGINE, revision=engine_rev)
        tracked(carrot, out / 'toolchain', ['LICENSE', 'std', 'packages'], revision=compiler_rev)
        ext = '.exe' if family == 'win32' else ''
        for name, src in [('programs/sprout-studio',args.studio),('programs/sprout-cli',args.cli),('bin/sprout',args.launcher),('bin/sprout-studio',args.launcher),('toolchain/bin/carrot',args.compiler)]:
            checked_copy(src, out / (name+ext), True)
        checked_copy(args.graphics, out/'lib'/graphics)
        checked_copy(args.reader, out/'lib'/args.reader.name)
        if getattr(args, 'draco', None) is not None:
            draco.stage(args.draco, args.platform, carrot, compiler_rev, out, tracked, checked_copy)
        libs = ['sprout_physics2d.lib', 'Jolt.lib'] if family == 'win32' else ['libsprout_physics2d.a', 'libJolt.a']
        for name in libs: checked_copy(args.physics/name, out/'lib'/name)
        if family == 'win32':
            if args.llvm_dll is None or args.llvm_dll.name != 'LLVM-C.dll': raise ValueError("LLVM-C.dll is required for the Windows compiler")
            checked_copy(args.llvm_dll, out/'toolchain/bin/LLVM-C.dll')
            if args.runtime_dll is None or args.runtime_dll.name != windows_runtime.NAME: raise ValueError(f"{windows_runtime.NAME} is required for Windows")
            for place in windows_runtime.PLACES: checked_copy(args.runtime_dll, out/place/windows_runtime.NAME)
            if getattr(args, 'draco', None) is not None:
                checked_copy(args.runtime_dll, out/'toolchain/lib'/windows_runtime.NAME)
            if dxc_dir is not None:
                # Load the pin from the same immutable engine tree as the
                # staged exporter. The publisher explicitly requested this.
                pin_dxc = json.loads(git(root, "show", f"{engine_rev}:packages/export/src/dxc-pin.json"))
                for row, data in dxc.verified(dxc_dir, pin_dxc, "x64"):
                    (out/'programs'/row['name']).write_bytes(data)
            windows_runtime.check(out)
        info={'schema':1,'product':'Sprout Studio','installed':True,'version':release,'platform':args.platform,
              'engineCommit':engine_rev,'compilerCommit':pin['commit'],
              'compilerVersion':pin['version'],'llvmVersion':details['llvm']}
        if args.seed_libraries:
            # Keep source SDK paths working for old projects. The launcher
            # selects this copy for new games so Carrot's checked source keys
            # are identical after installing the SDK anywhere.
            tracked(root, out / PORTABLE_ENGINE,
                    ["packages", "games", "carrot.toml", "carrot.lock", "LICENSE", "NOTICE", "LICENSES",
                     "toolchain/carrot.json", "toolchain/accesskit.json"], revision=engine_rev)
            info["seedEngineLibraryArchives"] = True
        first_party(out, strict=True)
        (out/'sprout-install.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf-8')
        # macOS relocation and Authenticode change the compiler executable.
        # Their packagers finalize against those exact bytes.
        if args.seed_libraries and family == "linux":
            finalize(out, native_env)
        out.rename(args.output)
    return args.output


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--engine',type=Path,default=ROOT);p.add_argument('--version',required=True)
    p.add_argument('--platform',choices=PLATFORMS,required=True)
    for arg in ['output','carrot-source','studio','cli','launcher','compiler','graphics','reader','physics']:
        p.add_argument('--'+arg,type=Path,required=True)
    p.add_argument('--llvm-dll',type=Path)
    p.add_argument('--runtime-dll',type=Path)
    p.add_argument('--draco', type=Path, help='native Draco provider built from the exact pinned compiler')
    p.add_argument('--dxc-redist', type=Path, help='publisher-reviewed pinned DXC directory (Windows only)')
    p.add_argument('--seed-libraries', action='store_true', help='prepare exact dev/release archives for new games')
    return p


if __name__ == '__main__':
    print(stage(parser().parse_args()))
