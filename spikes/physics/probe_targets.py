#!/usr/bin/env python3
"""Check Carrot archive ABI; optionally link the SAME native Jolt bridge with Android/iOS SDKs."""
import argparse
import os
from pathlib import Path
import struct
import subprocess
import sys
from verify import HERE, cmake_build, resolved, run

# Mach-O platform values distinguish arm64 Simulator from arm64 devices.
TARGETS = {
    "x86_64-pc-windows-msvc": ("coff", 0x8664),
    "aarch64-apple-darwin": ("macho", 1),
    "aarch64-linux-android": ("elf", 183),
    "x86_64-linux-android": ("elf", 62),
    "aarch64-apple-ios": ("macho", 2),
    "aarch64-apple-ios-sim": ("macho", 7),
}


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def verify_object(data, fmt, expected):
    if fmt == "coff":
        require(len(data) >= 20 and int.from_bytes(data[:2], "little") == expected, "wrong COFF machine")
    elif fmt == "elf":
        require(len(data) >= 64 and data[:6] == b"\x7fELF\x02\x01" and
                struct.unpack_from("<HH", data, 16) == (1, expected), "wrong ELF object or machine")
    else:
        require(len(data) >= 32 and struct.unpack_from("<II", data) == (0xfeedfacf, 0x0100000c),
                "not arm64 Mach-O")
        ncmds = struct.unpack_from("<I", data, 16)[0]
        offset = 32
        for _ in range(ncmds):
            cmd, size = struct.unpack_from("<II", data, offset)
            require(size >= 8 and offset + size <= len(data), "invalid load command")
            if cmd == 0x32:  # LC_BUILD_VERSION
                platform, minimum = struct.unpack_from("<II", data, offset + 8)
                require(platform == expected, "wrong Apple platform")
                if expected in (2, 7):
                    require(minimum == 15 << 16, "wrong iOS minimum version; expected 15.0")
                return
            offset += size
        # Carrot's deployment-version-free desktop Darwin triple may omit a
        # version command. The device and Simulator triples must *never* do so.
        require(expected == 1, "missing mobile Mach-O platform load command")


def captured(*args):
    return subprocess.check_output([str(x) for x in args], cwd=HERE, text=True).strip()


def check_archive(carrot, ar, nm, triple, directory):
    archive = directory / "libsprout_probe.a"
    env = dict(os.environ, CARROT_AR=str(ar))
    run(carrot, "build", "--lib", HERE / "mobile/probe.ct", "--target", triple, "--emit", "obj",
        "-j", "1", "-o", archive, env=env)
    members = captured(ar, "t", archive).splitlines()
    require(len(members) == 1, f"unexpected archive members: {members}")
    # Inspect the member itself, not just another object beside the archive.
    data = subprocess.check_output([str(ar), "p", str(archive), members[0]])
    verify_object(data, *TARGETS[triple])
    symbols = [s.split() for s in captured(nm, "-g", archive).splitlines()]
    names = {(s[-2], s[-1].lstrip("_")) for s in symbols if len(s) >= 2}
    require(("T", "sprout_box_probe") in names and ("U", "sprout_jolt_drop") in names,
            f"missing real FFI boundary in {triple}")
    print(f"PASS {triple}: archive format, platform, Carrot export and Jolt import", flush=True)
    return archive


def check_android_image(path, machine):
    """Check the final PIE, not just the input archive or successful linker exit."""
    data = path.read_bytes()
    require(len(data) >= 64 and data[:6] == b"\x7fELF\x02\x01" and
            struct.unpack_from("<HH", data, 16) == (3, machine), "not an Android PIE for this CPU")
    pos = struct.unpack_from("<Q", data, 32)[0]
    entry_size, count = struct.unpack_from("<HH", data, 54)
    require(entry_size >= 56 and pos + entry_size * count <= len(data), "invalid ELF program headers")
    loads, interpreter = 0, None
    for _ in range(count):
        kind, _, offset, vaddr, _, length, _, align = struct.unpack_from("<IIQQQQQQ", data, pos)
        if kind == 1:  # PT_LOAD
            require(align >= 16384 and (vaddr - offset) % 16384 == 0, "segment is not 16 KiB compatible")
            loads += 1
        if kind == 3:  # PT_INTERP
            interpreter = data[offset:offset + length]
        pos += entry_size
    require(loads and interpreter == b"/system/bin/linker64\x00", "missing Android interpreter or load segments")


def android_link(args, triple, directory, archive):
    ndk = args.ndk.resolve()
    abis = {"aarch64-linux-android": "arm64-v8a", "x86_64-linux-android": "x86_64"}
    toolchain = ndk / "build/cmake/android.toolchain.cmake"
    bin_name = "clang.exe" if os.name == "nt" else "clang"
    candidates = list((ndk / "toolchains/llvm/prebuilt").glob("*/bin/" + bin_name))
    require(toolchain.is_file() and len(candidates) == 1, "expected an extracted NDK for this host")
    clang = candidates[0]
    clangxx = clang.with_name("clang++" + (".exe" if os.name == "nt" else ""))
    libs = cmake_build(args.cmake, directory / "cpp", args.archive, args.jobs,
                       f"-DCMAKE_TOOLCHAIN_FILE={toolchain}", f"-DANDROID_ABI={abis[triple]}",
                       "-DANDROID_PLATFORM=android-29", "-DANDROID_STL=c++_static", tests=False)
    target = f"--target={triple}29"
    host = directory / "host.o"
    run(clang, target, "-c", HERE / "mobile/host.c", "-o", host)
    run(clangxx, target, "-static-libstdc++", host, archive, libs / "libsprout_jolt.a", libs / "libJolt.a",
        "-Wl,--no-undefined,-z,max-page-size=16384,-z,common-page-size=16384", "-o", directory / "sprout_probe")
    check_android_image(directory / "sprout_probe", TARGETS[triple][1])
    print(f"PASS {triple}: API 29 Android PIE linked; 16 KiB segments (not a device run)", flush=True)


def ios_link(args, triple, directory, archive):
    sim = triple.endswith("-sim")
    sdk = "iphonesimulator" if sim else "iphoneos"
    sdkroot = captured("xcrun", "--sdk", sdk, "--show-sdk-path")
    libs = cmake_build(args.cmake, directory / "cpp", args.archive, args.jobs, "-DCMAKE_SYSTEM_NAME=iOS",
                       f"-DCMAKE_OSX_SYSROOT={sdkroot}", "-DCMAKE_OSX_ARCHITECTURES=arm64",
                       "-DCMAKE_OSX_DEPLOYMENT_TARGET=15.0", tests=False)
    target = "--target=arm64-apple-ios15.0" + ("-simulator" if sim else "")
    base = ["xcrun", "--sdk", sdk]
    host = directory / "host.o"
    run(*base, "clang", target, "-isysroot", sdkroot, "-c", HERE / "mobile/host.c", "-o", host)
    run(*base, "clang++", target, "-isysroot", sdkroot, host, archive, libs / "libsprout_jolt.a",
        libs / "libJolt.a", "-o", directory / "sprout_probe")
    print(f"PASS {triple}: iOS 15+ SDK final executable linked (not a device run)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=TARGETS, action="append", help="repeat; default: all six")
    parser.add_argument("--carrot", default=os.environ.get("CARROT", "carrot"))
    parser.add_argument("--llvm-bin", type=Path, help="directory with llvm-ar and llvm-nm (default: PATH)")
    parser.add_argument("--build-dir", type=Path, default=HERE / "build" / "targets")
    parser.add_argument("--ndk", type=Path, help="also link real Android Jolt executables with this NDK root")
    parser.add_argument("--xcode", action="store_true", help="also link real iOS device/Simulator executables")
    parser.add_argument("--cmake", default="cmake")
    parser.add_argument("--archive", type=Path, help="offline copy of pinned Jolt .tar.gz")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    require(args.jobs > 0, "--jobs must be positive")
    require(not args.xcode or sys.platform == "darwin", "--xcode requires macOS and Xcode")
    carrot = resolved(args.carrot)
    tools = args.llvm_bin or Path()
    ar = resolved(tools / "llvm-ar")
    nm = resolved(tools / "llvm-nm")
    if args.ndk or args.xcode:
        args.cmake = resolved(args.cmake)
    for triple in args.target or TARGETS:
        directory = args.build_dir.resolve() / triple
        directory.mkdir(parents=True, exist_ok=True)
        archive = check_archive(carrot, ar, nm, triple, directory)
        if args.ndk and triple.endswith("android"):
            android_link(args, triple, directory, archive)
        if args.xcode and "apple-ios" in triple:
            ios_link(args, triple, directory, archive)


if __name__ == "__main__":
    main()
