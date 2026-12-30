"""Audit real, unsigned native game packages. Never signs or installs an app."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import stat
import struct
import subprocess
import tempfile
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[1]
GAMES = {name: ROOT / "games" / name / "mobile" for name in ("pong", "platformer")}
GAME = GAMES["pong"]
META = None
NATIVE = {
    "open", "close", "frame", "touch", "active", "width", "height", "abi",
}


def carrot_notice():
    return (Path(os.environ["CARROT_PACKAGES"]).parent / "LICENSE").read_bytes()


def run(argv, *, check=True):
    p = subprocess.run(list(map(str, argv)), cwd=ROOT, capture_output=True,
                       timeout=900, check=False)
    if check and p.returncode:
        raise RuntimeError(f"{argv[0]} returned {p.returncode}:\n"
                           f"{p.stdout.decode(errors='replace')}\n{p.stderr.decode(errors='replace')}")
    return p


def tool(llvm):
    prefix = os.environ.get("LLVM_SYS_231_PREFIX")
    if prefix and (Path(prefix) / "bin" / llvm).is_file():
        return str(Path(prefix) / "bin" / llvm)
    return shutil.which(llvm) or llvm


def macho(data, platform, *, executable):
    head = struct.unpack_from("<8I", data)
    assert head[0] == 0xFEEDFACF and head[1] == 0x0100000C
    assert head[3] == (2 if executable else 1)
    n, size = head[4:6]
    pos, platforms = 32, []
    for _ in range(n):
        kind, length = struct.unpack_from("<II", data, pos)
        assert 8 <= length <= size + 32 - pos
        if kind == 0x32:
            platforms.append(struct.unpack_from("<I", data, pos + 8)[0])
        if executable:
            assert kind != 0x1D, "must not silently ad-hoc sign the app"
        pos += length
    assert pos == 32 + size and platforms == [platform], (platforms, platform)


def elf(data, machine, filetype):
    assert data[:7] == b"\x7fELF\x02\x01\x01"
    assert struct.unpack_from("<HH", data, 16) == (filetype, machine)


def symbols(data):
    names = {m.group(1).decode() for m in re.finditer(rb"(?m)\b_?sprout_game_mobile_(\w+)\s*$", data)}
    assert names == NATIVE, names


def portable(tmp, jolt):
    # The game's public ABI is called by separately compiled C, with no mobile
    # OS mocked. Only claim native behavior on this (Linux) host.
    run(["carrot", "test", GAME, "--locked", "--offline"])
    output = tmp / "game.a"
    run(["carrot", "build", GAME, "--locked", "--offline", "--release", "-j1", "-o", output])
    test = tmp / "game-check"
    if META.get("jolt"):
        if not jolt:
            raise SystemExit("--jolt-native-lib required: path to your existing Linux libsprout_physics2d.a / libJolt.a")
        obj = tmp / "check.o"
        run([os.getenv("CC", "cc"), "-O2", "-Wall", "-Wextra", "-Werror",
             "-I" + str(ROOT / "cli/src/mobile_sdk"), "-c", ROOT / "scripts/fixtures/mobile_platformer_smoke.c", "-o", obj])
        run([os.getenv("CXX", "c++"), obj, output, jolt / "libsprout_physics2d.a", jolt / "libJolt.a",
             "-lm", "-ldl", "-lpthread", "-o", test])
    else:
        run([os.getenv("CC", "cc"), "-O2", "-Wall", "-Wextra", "-Werror",
             "-I" + str(ROOT / "cli/src/mobile_sdk"), ROOT / "scripts/fixtures/mobile_game_smoke.c",
             output, "-lm", "-ldl", "-lpthread", "-o", test])
    print(run([test]).stdout.decode().strip())
    for triple, machine in [("aarch64-linux-android", 183), ("x86_64-linux-android", 62),
                            ("aarch64-apple-ios", 2), ("aarch64-apple-ios-sim", 7)]:
        path = tmp / (triple + ".a")
        run(["carrot", "build", GAME, "--locked", "--offline", "--release",
             "--target", triple, "-j1", "-o", path])
        symbols(run([tool("llvm-nm"), "--defined-only", path]).stdout)
        objects = run([tool("llvm-ar"), "t", path]).stdout.decode().splitlines()
        assert objects
        for member in objects:
            data = run([tool("llvm-ar"), "p", path, member]).stdout
            if "apple" in triple:
                macho(data, machine, executable=False)
            else:
                elf(data, machine, 1)
        print(f"{triple}: {len(objects)} native objects and all eight external game symbols")


def android(path, z, tmp):
    sdk_env = os.environ.get("ANDROID_SDK_ROOT") or os.environ["ANDROID_HOME"]
    sdk = Path(sdk_env) / "build-tools/35.0.0"
    assert z.read("AndroidManifest.xml")[:4] == b"\x03\x00\x08\x00"
    dex = z.read("classes.dex")
    assert dex[:4] == b"dex\n" and b"Lorg/sprout/engine/GameScreen;" in dex
    assert z.read("assets/licenses/Sprout-MIT.txt") == (ROOT / "LICENSE").read_bytes()
    assert z.read("assets/licenses/Carrot-MIT.txt") == carrot_notice()
    assert z.read("assets/README.md") == (GAME / "README.md").read_bytes()
    if META.get("jolt"):
        assert z.read("assets/licenses/Jolt-MIT.txt") == (ROOT / "packages/physics/licenses/Jolt-MIT.txt").read_bytes()
        for name in ("Android-NDK.txt", "Android-NDK-toolchain.txt"):
            assert len(z.read("assets/licenses/" + name)) > 1000
    badging = run([sdk / "aapt2", "dump", "badging", path]).stdout.decode()
    for expected in [f"package: name='{META['application_id']}' versionCode='1' versionName='0.1.0'",
                     "minSdkVersion:'29'", "targetSdkVersion:'35'", f"application: label='{META['title']}'",
                     "launchable-activity: name='org.sprout.engine.GameScreen'", "native-code: 'arm64-v8a' 'x86_64'"]:
        assert expected in badging, (expected, badging)
    run([sdk / "zipalign", "-c", "-P", "16", "4", path])
    signer = run(["java", "-jar", sdk / "lib/apksigner.jar", "verify", "--verbose", path], check=False)
    assert signer.returncode and b"DOES NOT VERIFY" in (signer.stdout + signer.stderr), signer
    for abi, machine in [("arm64-v8a", 183), ("x86_64", 62)]:
        info = z.getinfo(f"lib/{abi}/libsproutgame.so")
        assert info.compress_type == zipfile.ZIP_STORED
        data = z.read(info)
        elf(data, machine, 3)
        so = tmp / (abi + ".so")
        so.write_bytes(data)
        names = run([tool("llvm-nm"), "-D", "--defined-only", so]).stdout
        symbols(names)
        for method in ["nOpen", "nClose", "nFrame", "nTouch", "nActive", "nWidth", "nHeight"]:
            assert ("Java_org_sprout_engine_GameScreen_" + method).encode() in names
        dynamic = run([tool("llvm-readelf"), "-d", so]).stdout
        required = {d.decode() for d in re.findall(rb"\(NEEDED\).*?\[(.*?)\]", dynamic)}
        assert required <= {"libc.so", "libm.so", "libdl.so", "libandroid.so", "liblog.so"}
        assert "libc.so" in required, required
    print("Android: binary launcher manifest, DEX, 16-KiB alignment, both ELF/JNI ABIs, unsigned")


def apple(kind, z):
    sim = kind == "ios-simulator"
    base = "SproutGame.app/" if sim else "Payload/SproutGame.app/"
    plist = plistlib.loads(z.read(base + "Info.plist"))
    assert plist["CFBundleIdentifier"] == META["application_id"] and plist["CFBundleDisplayName"] == META["title"]
    assert plist["CFBundleShortVersionString"] == "0.1.0" and plist["MinimumOSVersion"] == "15.0"
    assert plist["CFBundleSupportedPlatforms"] == ["iPhoneSimulator" if sim else "iPhoneOS"]
    assert not any(n.lower().startswith((base + "resources/").lower()) for n in z.namelist()), "macOS reads Resources/ as an old bundle"
    name = base + plist["CFBundleExecutable"]
    assert stat.S_IMODE(z.getinfo(name).external_attr >> 16) & 0o111
    macho(z.read(name), 7 if sim else 2, executable=True)
    assert all(not n.endswith("embedded.mobileprovision") and "/_CodeSignature/" not in n for n in z.namelist())
    assert z.read(base + "game/licenses/Sprout-MIT.txt") == (ROOT / "LICENSE").read_bytes()
    assert z.read(base + "game/licenses/Carrot-MIT.txt") == carrot_notice()
    assert z.read(base + "game/README.md") == (GAME / "README.md").read_bytes()
    if META.get("jolt"):
        assert z.read(base + "game/licenses/Jolt-MIT.txt") == (ROOT / "packages/physics/licenses/Jolt-MIT.txt").read_bytes()
    print(f"{kind}: unsigned ARM64 platform-specific Mach-O, executable permissions, Info.plist and resources")


def export(cli, kind, tmp, destination):
    ext = {"android": ".apk", "ios": ".ipa", "ios-simulator": ".zip"}[kind]
    name = "probe-" + uuid.uuid4().hex + ext
    path = GAME / name
    cmd = [cli, "export", kind, "--project-root", GAME, "--engine", ROOT,
           "--output", name, "--file", "README.md", "--json"]
    try:
        receipt = json.loads(run(cmd).stdout)
        raw = path.read_bytes()
        assert receipt["sha256"] == hashlib.sha256(raw).hexdigest() and receipt["bytes"] == len(raw)
        assert receipt["signing"] == "unsigned" and not receipt["installed"] and not receipt["executed"]
        assert receipt["target"] == kind and receipt["application_id"] == META["application_id"]
        assert not receipt["cleanup_pending"]
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
            if kind == "android":
                android(path, z, tmp)
            else:
                apple(kind, z)
        rejected = run(cmd, check=False)
        assert rejected.returncode and json.loads(rejected.stdout)["code"] == "output_exists"
        assert path.read_bytes() == raw
        print(f"{kind}: {len(raw):,} bytes; sha256 {receipt['sha256']}")
        if destination:
            destination.mkdir(parents=True, exist_ok=True)
            out = destination / ("sprout-" + GAME.parent.name + "-" + kind + ext)
            with out.open("xb") as file:
                file.write(raw)
            (destination / (out.name + ".receipt.json")).write_text(json.dumps(receipt, indent=2) + "\n")
    finally:
        path.unlink(missing_ok=True)


def main():
    global GAME, META
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=["portable", "android", "apple"])
    parser.add_argument("--cli", type=Path)
    parser.add_argument("--game", choices=sorted(GAMES), default="pong")
    parser.add_argument("--jolt-native-lib", type=Path, help="host build/stage/lib for the platformer's portable gate")
    parser.add_argument("--out", type=Path, help="copy audited unsigned packages here; refuses existing files")
    args = parser.parse_args()
    GAME = GAMES[args.game]
    META = json.loads((GAME / "sprout.mobile.json").read_text())
    with tempfile.TemporaryDirectory(prefix="sprout-native-game-") as work:
        tmp = Path(work)
        if args.platform == "portable":
            portable(tmp, args.jolt_native_lib)
        else:
            if not args.cli:
                parser.error("--cli must point to a built Sprout executable")
            for kind in (["android"] if args.platform == "android" else ["ios-simulator", "ios"]):
                export(args.cli.resolve(), kind, tmp, args.out)


if __name__ == "__main__":
    main()
