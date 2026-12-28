"""Build the pinned, noticed Sprout Jolt providers for native mobile games.

This build helper only compiles and stages approved native dependencies. It
does not run, sign or install an application; export itself remains in Carrot.
"""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
JOLT_SHA = "834644d7e9dffee9be0220748015667649d3361611b01c7e6839a5eb58e89711"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=("android", "apple"))
    parser.add_argument("--out", required=True, type=Path, help="SPROUT_MOBILE_JOLT install root")
    parser.add_argument("--work", type=Path, help="optional reusable CMake build root")
    parser.add_argument("--archive", type=Path, help="offline copy of pinned Jolt source archive")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    if not 1 <= args.jobs <= 32:
        parser.error("--jobs must be 1..32")
    args.out = args.out.resolve()
    shared = ["-DCMAKE_BUILD_TYPE=Release", "-DBUILD_TESTING=OFF"]
    if args.archive:
        archive = args.archive.resolve()
        if hashlib.sha256(archive.read_bytes()).hexdigest() != JOLT_SHA:
            parser.error("--archive does not match the repository's Jolt source receipt")
        shared += [f"-DSPROUT_JOLT_ARCHIVE={archive}"]
    if args.target == "android":
        ndk = os.environ.get("ANDROID_NDK_HOME")
        if not ndk:
            parser.error("set ANDROID_NDK_HOME to NDK 27.3.13750724")
        ndk = Path(ndk)
        if "Pkg.Revision = 27.3.13750724" not in (ndk / "source.properties").read_text():
            parser.error("configure NDK r27d; this provider receipt is for 27.3.13750724")
        shared += [f"-DCMAKE_TOOLCHAIN_FILE={ndk}/build/cmake/android.toolchain.cmake",
                   "-DANDROID_PLATFORM=android-29", "-DANDROID_STL=c++_static"]
        targets = {abi: [f"-DANDROID_ABI={abi}"] for abi in ("arm64-v8a", "x86_64")}
    else:
        if sys.platform != "darwin" or platform.machine() != "arm64":
            parser.error("use an Apple Silicon Mac with Xcode; a Linux cross-archive is not an Apple app")
        targets = {}
        for sdk in ("iphoneos", "iphonesimulator"):
            sdkroot = subprocess.check_output(["xcrun", "--sdk", sdk, "--show-sdk-path"], text=True).strip()
            targets[sdk] = ["-DCMAKE_SYSTEM_NAME=iOS", f"-DCMAKE_OSX_SYSROOT={sdkroot}",
                            "-DCMAKE_OSX_ARCHITECTURES=arm64", "-DCMAKE_OSX_DEPLOYMENT_TARGET=15.0",
                            "-DCMAKE_XCODE_ATTRIBUTE_CODE_SIGNING_ALLOWED=NO"]
    with tempfile.TemporaryDirectory(prefix="sprout-physics-build-") as tmp:
        for target, specific in targets.items():
            dest = args.out / target
            build = (args.work.resolve() if args.work else Path(tmp)) / target
            subprocess.run(["cmake", "-S", str(ROOT / "packages/physics"), "-B", str(build),
                            *shared, *specific, f"-DCMAKE_INSTALL_PREFIX={dest}"], check=True)
            subprocess.run(["cmake", "--build", str(build), "--target", "install", "--config", "Release",
                            "--parallel", str(args.jobs)], check=True)
            for name in ("lib/libsprout_physics2d.a", "lib/libJolt.a",
                         "share/licenses/sprout_physics/Jolt-MIT.txt"):
                assert (dest / name).is_file()
            print(f"{target}: {dest}", flush=True)


if __name__ == "__main__":
    main()
