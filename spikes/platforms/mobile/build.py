#!/usr/bin/env python3
"""Build/check M0 native archives, optional SDK hosts, or the Linux/macOS C probe. Never install on a device."""
import argparse
import os
from pathlib import Path
import platform
import plistlib
import shutil
import struct
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ANDROID = {"arm64-v8a": ("aarch64-linux-android", 183), "x86_64": ("x86_64-linux-android", 62)}
APPLE = {"aarch64-apple-ios": 2, "aarch64-apple-ios-sim": 7}
EXPORTS = ("abi", "click", "open", "draw", "close")


def run(argv, **kwargs):
    return subprocess.run([str(x) for x in argv], check=True, **kwargs)


def command(name):
    exe = shutil.which(name)
    if not exe:
        raise SystemExit(f"required tool not found: {name}")
    return exe


def library(args, out, triple=None):
    out.parent.mkdir(parents=True, exist_ok=True)
    run([args.carrot, "build", HERE, *(["--target", triple] if triple else []),
         *(["--release"] if args.release else []), "-o", out])


def provider(args, triple):
    """The pinned wgpu library that `packages/gpu/tools/provider.py --target` put in DIR/<triple>."""
    if not args.wgpu:
        return None
    found = list((args.wgpu / triple).glob("libwgpu_native.*"))
    if len(found) != 1:
        raise SystemExit(f"expected one libwgpu_native in {args.wgpu / triple}")
    return found[0]


def archive_checks(args, tmp):
    ar, nm = command("llvm-ar"), command("llvm-nm")
    for triple in (*[row[0] for row in ANDROID.values()], *APPLE):
        out = tmp / f"{triple}.a"
        library(args, out, triple)
        symbols = run([nm, "--extern-only", "--defined-only", out], capture_output=True, text=True).stdout.splitlines()
        for export in EXPORTS:
            name = ("_" if triple in APPLE else "") + "sprout_mobile_" + export
            if not any(row.split()[-1:] == [name] for row in symbols):
                raise RuntimeError(f"missing C ABI export {triple}/{name}")
        members = run([ar, "t", out], capture_output=True, text=True).stdout.splitlines()
        if not members:
            raise RuntimeError(f"empty archive: {out}")
        for member in members:
            data = run([ar, "p", out, member], capture_output=True).stdout
            if triple not in APPLE:
                machine = next(arch for target, arch in ANDROID.values() if triple == target)
                if data[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<HH", data, 16) != (1, machine):
                    raise RuntimeError(f"wrong Android object in {out}: {member}")
            else:
                magic, cpu, _, kind, count = struct.unpack_from("<IIIII", data)
                if (magic, cpu, kind) != (0xFEEDFACF, 0x0100000C, 1):
                    raise RuntimeError(f"wrong Apple object in {out}: {member}")
                off = 32
                for _ in range(count):
                    cmd, size = struct.unpack_from("<II", data, off)
                    if cmd == 0x32:
                        if struct.unpack_from("<II", data, off+8) != (APPLE[triple], 15 << 16):
                            raise RuntimeError(f"wrong platform/deployment target in {out}: {member}")
                        break
                    if size < 8: raise RuntimeError("invalid load command")
                    off += size
                else: raise RuntimeError(f"no target version in {out}: {member}")
        print(f"{triple}: {len(members)} target object(s), five public C ABI symbols; not executed", flush=True)


def android(args, tmp):
    sdk_value = args.sdk or os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME")
    ndk_value = args.ndk or os.environ.get("ANDROID_NDK_HOME")
    if not sdk_value or not ndk_value: raise SystemExit("Pass --sdk and --ndk, or set ANDROID_SDK_ROOT and ANDROID_NDK_HOME")
    sdk, ndk = Path(sdk_value).resolve(), Path(ndk_value).resolve()
    jar = sdk / "platforms/android-35/android.jar"
    tools = sdk / "build-tools/35.0.0"
    bins = list((ndk / "toolchains/llvm/prebuilt").glob("*/bin"))
    if not jar.is_file() or not (tools/"aapt2").is_file() or len(bins) != 1:
        raise SystemExit("expected SDK platform 35, build-tools 35.0.0 and an Android NDK for this host")
    libs = {}
    for abi, (triple, _) in ANDROID.items():
        lib = tmp / f"{triple}.a"
        library(args, lib, triple)
        libs[abi] = tmp / f"{triple}.so"
        run([bins[0] / (triple + "29-clang"), "-fPIC", "-shared", "-O2", "-Wall", "-Wextra", "-Werror",
             "-Wl,--no-undefined,-z,max-page-size=16384", HERE/"android/bridge.c", lib,
             "-landroid", "-llog", "-ldl", "-lm", "-o", libs[abi]])
    classes, dex = tmp / "classes", tmp / "dex"
    classes.mkdir()
    dex.mkdir()
    javac = [command("javac")] if shutil.which("javac") else [command("java"), "-m", "jdk.compiler/com.sun.tools.javac.Main"]
    run([*javac, "-source", "8", "-target", "8", "-bootclasspath", jar, "-d", classes, HERE/"android/Probe.java"])
    run([tools/"d8", "--min-api", "29", "--lib", jar, "--output", dex, *sorted(classes.rglob("*.class"))])
    raw = tmp / "resources.apk"
    run([tools/"aapt2", "link", "-I", jar, "--manifest", HERE/"android/AndroidManifest.xml", "-o", raw])
    with zipfile.ZipFile(raw, "a") as pkg:
        pkg.write(dex/"classes.dex", "classes.dex", zipfile.ZIP_DEFLATED)
        for abi, lib in libs.items():
            pkg.write(lib, f"lib/{abi}/libsproutprobe.so", zipfile.ZIP_STORED)
            gpu = provider(args, ANDROID[abi][0])
            if gpu: pkg.write(gpu, f"lib/{abi}/libwgpu_native.so", zipfile.ZIP_STORED)
    aligned = tmp / "aligned.apk"
    run([tools/"zipalign", "-P", "16", "-f", "4", raw, aligned])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.debug_sign:
        key = tmp / "throwaway-debug.p12"
        run([command("keytool"), "-genkeypair", "-noprompt", "-storetype", "PKCS12",
             "-keystore", key, "-keyalg", "RSA", "-keysize", "2048", "-alias", "debug", "-dname", "CN=Sprout local smoke only",
             "-storepass", "android", "-keypass", "android", "-validity", "7"], stdout=subprocess.DEVNULL)
        run([tools/"apksigner", "sign", "--ks", key, "--ks-pass", "pass:android", "--out", args.out, aligned])
        run([tools/"apksigner", "verify", "--verbose", args.out])
    else:
        shutil.copyfile(aligned, args.out)
    print(f"{args.out}: {'throwaway debug signature' if args.debug_sign else 'unsigned'}; not installed or run")


def simulator(args, tmp):
    if platform.system() != "Darwin": raise SystemExit("Apple Silicon macOS + Xcode are required for an actual simulator app")
    lib = tmp / "ios-sim.a"
    library(args, lib, "aarch64-apple-ios-sim")
    app = args.out
    app.mkdir(parents=True, exist_ok=True)
    gpu = provider(args, "aarch64-apple-ios-sim")
    # An app cannot carry a loose dylib, so the provider is linked into it and exported for Carrot to find.
    linked = ["-force_load", gpu, "-Wl,-export_dynamic", "-framework", "IOSurface", "-framework", "CoreGraphics"] if gpu else []
    run(["xcrun", "--sdk", "iphonesimulator", "clang", "-target", "arm64-apple-ios15.0-simulator", "-fobjc-arc",
         HERE/"ios/main.m", lib, *linked, "-framework", "CoreFoundation", "-framework", "AudioToolbox",
         "-framework", "CoreAudio", "-framework", "AVFoundation", "-framework", "AVFAudio", "-framework", "Foundation", "-framework", "UIKit",
         "-framework", "QuartzCore", "-framework", "Metal", "-o", app/"SproutProbe"])
    info = {"CFBundleIdentifier": "org.sprout.spike", "CFBundleName": "SproutProbe", "CFBundleVersion": "1",
            "CFBundleShortVersionString": "0.1.0", "CFBundlePackageType": "APPL", "CFBundleExecutable": "SproutProbe",
            "LSRequiresIPhoneOS": True, "MinimumOSVersion": "15.0", "UIDeviceFamily": [1, 2],
            "CFBundleSupportedPlatforms": ["iPhoneSimulator"], "UILaunchScreen": {}}
    (app/"Info.plist").write_bytes(plistlib.dumps(info))
    run(["codesign", "--force", "--sign", "-", app])
    print(f"{app}: local simulator application; not installed or run")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("host", "archives", "android", "ios-sim"))
    parser.add_argument("--out", type=Path, help="APK or .app output path")
    parser.add_argument("--carrot", default=os.environ.get("CARROT", "carrot"))
    parser.add_argument("--release", action="store_true")
    parser.add_argument("--debug-sign", action="store_true", help="Android: temporary local debug signature, not a distribution key")
    parser.add_argument("--wgpu", type=Path, help="directory with <triple>/libwgpu_native.{so,a} to put in the app")
    parser.add_argument("--sdk")
    parser.add_argument("--ndk")
    args = parser.parse_args()
    if args.task in ("android", "ios-sim") and not args.out: parser.error("this task requires --out")
    if args.debug_sign and args.task != "android": parser.error("--debug-sign applies only to Android")
    if args.out: args.out = args.out.resolve()
    if args.wgpu: args.wgpu = args.wgpu.resolve()
    with tempfile.TemporaryDirectory(prefix="sprout-native-") as directory:
        tmp = Path(directory)
        if args.task == "host":
            lib = tmp / "sprout.a"
            library(args, lib)
            run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", HERE/"test_abi.c", lib,
                 "-lm", *(["-ldl", "-pthread"] if platform.system() == "Linux" else []), "-o", tmp/"probe"])
            run([tmp/"probe"]); print("Native Carrot C ABI: PCM size/content, buffer guards, and invalid input passed")
        elif args.task == "archives": archive_checks(args, tmp)
        elif args.task == "android": android(args, tmp)
        else: simulator(args, tmp)

if __name__ == "__main__":
    main()
