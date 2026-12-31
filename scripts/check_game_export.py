#!/usr/bin/env python3
"""Check exported games.

  make SPROUT PROJECT PACKAGE.zip   export a project and inspect the package
  faults SPROUT                     projects that cannot be exported, and one without code
  run PACKAGE.zip [--picture FILE]  unpack it and play it with real key presses
  linux-floor PACKAGE.zip          inspect glibc requirements without running it
  names PACKAGE.zip                 play games/hud-demo as a screen reader does (Windows)
  cross SPROUT PROJECT TARGET       export a scene package for another desktop target
  media SPROUT [--pack]             check unused-file listing and keep rules

`run` and `names` need nothing from this repository, so that it can be copied to a computer
without Carrot or Sprout.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

MANIFEST = "sprout-export.json"
# The exact upstream notices are checked in at the compiler pin.
CARROT_NOTICES = {
    "wgpu-MIT.txt": "gpu/native/LICENSE.MIT",
    "wgpu-APACHE.txt": "gpu/native/LICENSE.APACHE",
    "WebGPU-BSD.txt": "gpu/native/LICENSE.webgpu",
    "AccessKit-MIT.txt": "radish/native/LICENSE.accesskit",
    "DejaVu-fonts.txt": "fonts/LICENSE-DEJAVU.txt",
    "Inter-font.txt": "fonts/LICENSE-INTER.txt",
    "Unicode.txt": "unicode/LICENSE-UNICODE.txt",
}
# Packages that only Studio and the CLI have, with the remote service. A linked
# file leaves its path in the program.
EDITOR = [b"editor_play", b"sprout_editor", b"editor3d", b"script_host", b"editor/desktop", b"editor\\desktop",
          b"packages/remote", b"packages\\remote", b"SPROUT_REMOTE"]
TARGET_IMAGES = {
    "x86_64-unknown-linux-gnu": ("elf", 62),
    "aarch64-unknown-linux-gnu": ("elf", 183),
    "x86_64-pc-windows-msvc": ("pe", 0x8664),
    "aarch64-pc-windows-msvc": ("pe", 0xaa64),
    "aarch64-apple-darwin": ("macho", 0x0100000c),
}


def target_image_matches(data, target, library=False):
    """The executable/library header belongs to the manifest's target triple."""
    if len(data) < 8 or target not in TARGET_IMAGES:
        return False
    kind, machine = TARGET_IMAGES[target]
    if kind == "elf":
        if len(data) < 64 or data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
            return False
        if int.from_bytes(data[16:18], "little") not in (2, 3):
            return False
        if int.from_bytes(data[18:20], "little") != machine:
            return False
        return library or int.from_bytes(data[24:32], "little") != 0
    if kind == "pe":
        if len(data) < 64 or data[:2] != b"MZ":
            return False
        pe = int.from_bytes(data[60:64], "little")
        if pe < 64 or pe + 26 > len(data):
            return False
        chars = int.from_bytes(data[pe + 22:pe + 24], "little")
        return (data[pe:pe + 4] == b"PE\0\0"
                and int.from_bytes(data[pe + 4:pe + 6], "little") == machine
                and int.from_bytes(data[pe + 20:pe + 22], "little") >= 2
                and int.from_bytes(data[pe + 24:pe + 26], "little") == 0x20b
                and (chars & 2) == 2
                and (library or (chars & 0x2000) == 0))
    if kind == "macho":
        if len(data) < 32:
            return False
        return (int.from_bytes(data[0:4], "little") == 0xfeedfacf
                and int.from_bytes(data[4:8], "little") == machine
                and int.from_bytes(data[12:16], "little") == (6 if library else 2))
    return False


def native_sidecar(path):
    name = Path(path).name
    roots = ("libwgpu_native", "wgpu_native", "libaccesskit-", "accesskit-", "libcarrot_draco",
             "carrot_draco", "libktx", "ktx", "vcruntime140", "dxcompiler", "dxil")
    return name.startswith(roots) and name.endswith((".so", ".so.4", ".dylib", ".dll"))


def inspect(package):
    """The manifest agrees with the files and the target's native headers. Returns the manifest."""
    with zipfile.ZipFile(package) as z:
        assert z.testzip() is None
        manifest = json.loads(z.read(MANIFEST))
        names = z.namelist()
        assert len(names) == len(set(names))
        assert set(names) == {row["path"] for row in manifest["files"]} | {MANIFEST}, names
        assert not any(Path(n).is_absolute() or ".." in Path(n).parts or "\\" in n for n in names), names
        native_target = manifest["target"] in TARGET_IMAGES
        for row in manifest["files"]:
            content = z.read(row["path"])
            assert len(content) == row["bytes"], row
            assert hashlib.sha256(content).hexdigest() == row["sha256"], row
            if native_target and native_sidecar(row["path"]):
                assert target_image_matches(content, manifest["target"], library=True), (
                    row["path"], manifest["target"])
        program = z.read(manifest["entry"])
        if native_target:
            assert target_image_matches(program, manifest["target"]), (
                manifest["entry"], manifest["target"], program[:20])
        found = [word.decode() for word in EDITOR if word in program]
        assert not found, f"code of the editor is in the game: {found}"
        assert not any(n.endswith((".ct", "carrot.toml")) for n in names), "source code is in the package"
    return manifest


def inspect_notices(package, carrot_packages):
    """Check every supplied notice byte-for-byte, not just its archive name."""
    engine = Path(__file__).resolve().parents[1] / "packages"
    expected = {name: carrot_packages / path for name, path in CARROT_NOTICES.items()}
    expected["Jolt-MIT.txt"] = engine / "physics" / "licenses" / "Jolt-MIT.txt"
    expected["Carrot-MIT.txt"] = carrot_packages.parent / "LICENSE"
    expected["Sprout-MIT.txt"] = engine.parent / "LICENSE"
    with zipfile.ZipFile(package) as archive:
        if any("accesskit-" in Path(name).name for name in archive.namelist()):
            expected["AccessKit-chromium.txt"] = engine / "export" / "src" / "licenses" / "AccessKit-chromium.txt"
        providers = [n for n in archive.namelist() if Path(n).name in
                     ("libcarrot_draco.so", "libcarrot_draco.dylib", "carrot_draco.dll")]
        if (directory := os.environ.get("SPROUT_DRACO_REDIST_DIR")):
            assert len(providers) == 1, "publisher-selected Draco provider missing from archive"
            source = Path(directory)
            assert archive.read(providers[0]) == (source / Path(providers[0]).name).read_bytes()
            expected["Draco-LICENSE.txt"] = source / "LICENSE-DRACO"
            expected["Draco-NOTICE.md"] = source / "NOTICE-DRACO.md"
        elif providers:
            assert len(providers) == 1, "ambiguous native codec providers"
            source = carrot_packages.parent / "lib"
            expected["Draco-LICENSE.txt"] = source / "LICENSE-DRACO"
            expected["Draco-NOTICE.md"] = source / "NOTICE-DRACO.md"
        for name, source in expected.items():
            matches = [path for path in archive.namelist() if path == f"licenses/{name}"
                       or path.endswith(f".app/Contents/Resources/licenses/{name}")]
            assert len(matches) == 1, (name, matches)
            assert archive.read(matches[0]) == source.read_bytes(), name


def system_only(package, manifest):
    """The program needs no library that only a developer has."""
    if sys.platform not in ("linux", "darwin"):
        return
    with tempfile.TemporaryDirectory() as temp:
        with zipfile.ZipFile(package) as z:
            files = [z.extract(row["path"], temp) for row in manifest["files"]
                     if row["path"] == manifest["entry"] or row["path"].endswith((".so", ".dylib"))]
        for file in files:
            tool = ["otool", "-L", file] if sys.platform == "darwin" else ["readelf", "-d", file]
            words = subprocess.run(tool, capture_output=True, text=True, check=True).stdout
            needs = re.findall(r"^\t(\S+) \(", words, re.M) if sys.platform == "darwin" else \
                re.findall(r"NEEDED.*\[(.*)\]", words)
            if sys.platform == "darwin" and file.endswith(".dylib"):
                # BLOCKED(carrot#2273): the first line of a library is its own name, and
                # that of the graphics library is where it was built.
                own = subprocess.run(["otool", "-D", file], capture_output=True, text=True, check=True).stdout
                needs = [n for n in needs if n not in own.splitlines()[1:]]
            print(f"{Path(file).name} needs {', '.join(needs)}")
            odd = [n for n in needs if re.search(r"homebrew|/usr/local|runner|ssl|crypto|jolt", n, re.I)]
            assert not odd, odd


def glibc_version(text):
    if not re.fullmatch(r"\d+\.\d+(?:\.\d+)?", text):
        raise argparse.ArgumentTypeError("use a glibc version like 2.36")
    numbers = tuple(map(int, text.split(".")))
    return numbers + (0,) * (3 - len(numbers))


def glibc_floor(version_info):
    """Version needs, not definitions; a bundled library may define versions too."""
    needed = version_info.partition("Version needs section")[2].partition("\nVersion ")[0]
    versions = []
    for symbol in re.findall(r"\bName: GLIBC_(\S+)", needed):
        if symbol == "ABI_DT_RELR":
            versions.append((2, 36, 0))
        else:
            try:
                versions.append(glibc_version(symbol))
            except argparse.ArgumentTypeError as e:
                raise ValueError(f"cannot certify a glibc floor for GLIBC_{symbol}") from e
    return max(versions, default=None)


def linux_floor(package, at_most=None):
    manifest = inspect(package)
    if not manifest["target"].endswith("-unknown-linux-gnu"):
        raise ValueError(f"not a glibc Linux export: {manifest['target']}")
    floors = {}
    env = {**os.environ, "LC_ALL": "C"}
    with tempfile.TemporaryDirectory() as temp, zipfile.ZipFile(package) as archive:
        for row in manifest["files"]:
            path = row["path"]
            if path != manifest["entry"] and not re.search(r"\.so(?:\.\d+)*$", path):
                continue
            elf = archive.extract(path, temp)
            info = subprocess.check_output(["readelf", "--version-info", elf], text=True, env=env)
            floor = glibc_floor(info)
            if floor is not None:
                floors[path] = floor
    found = max(floors.values(), default=None)
    def version(v):
        return ".".join(map(str, v if v[-1] else v[:2]))
    for path, floor in sorted(floors.items()):
        print(f"{path}: GLIBC_{version(floor)}")
    print(f"Bundled glibc floor: {version(found)}" if found is not None else "No versioned glibc needs found")
    if at_most is not None and found is not None and found > at_most:
        raise ValueError(f"glibc {version(found)} exceeds the selected {version(at_most)} floor")
    return found


def make(sprout, project, package, target="desktop", env=None, engine=None):
    package = Path(package).resolve()
    package.unlink(missing_ok=True)
    base = [str(Path(sprout).resolve()), "export", target, "--project-root", str(Path(project).resolve())]
    if engine:
        base += ["--engine", str(Path(engine).resolve())]
    began = time.monotonic()
    done = subprocess.run([*base, "--output", str(package), "--json"], capture_output=True, timeout=1500, env=env)
    assert done.returncode == 0, (done.stdout, done.stderr.decode(errors="replace")[-4000:])
    receipt = json.loads(done.stdout)
    raw = package.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == receipt["sha256"] and len(raw) == receipt["bytes"], receipt
    manifest = inspect(package)
    assert manifest["target"] == receipt["target"], (manifest["target"], receipt["target"])
    assert manifest["entry"] == receipt["entry"] and len(manifest["files"]) + 1 == receipt["files"]
    assert receipt["missing"] == [], receipt
    uses_reader = bool(os.environ.get("CARROT_ACCESSKIT_LIBRARY"))
    if target == "desktop":
        assert receipt["screen_reader"] or not uses_reader, receipt
    assert receipt["screen_reader"] == any("accesskit-" in Path(r["path"]).name for r in manifest["files"]), receipt
    packages = Path(os.environ.get("CARROT_PACKAGES", Path(__file__).resolve().parents[1] / ".toolchain/carrot/packages"))
    inspect_notices(package, packages)
    system_only(package, manifest)
    # An export never takes the place of a file without being told to.
    again = subprocess.run([*base, "--output", str(package), "--json"], capture_output=True, timeout=300, env=env)
    assert again.returncode != 0 and json.loads(again.stdout)["code"] == "output_exists", again.stdout
    assert package.read_bytes() == raw
    print(f"Made {package.name} in {time.monotonic() - began:.0f} s: {receipt['files']} files, {len(raw)} bytes")
    return receipt, manifest


def cross(sprout, project, target, wgpu=None, engine=None, emulator=None, sysroot=None, run_scene=False):
    """Export a Studio scene project for another desktop target and verify it."""
    if not (target in TARGET_IMAGES and target != "wasm32-browser"):
        raise ValueError(f"unsupported cross target: {target}")
    if bool(emulator) != bool(sysroot):
        raise ValueError("--emulator and --sysroot must be supplied together")
    env = os.environ.copy()
    if wgpu:
        target_key = {
            "x86_64-unknown-linux-gnu": "X86_64_UNKNOWN_LINUX_GNU",
            "aarch64-unknown-linux-gnu": "AARCH64_UNKNOWN_LINUX_GNU",
            "x86_64-pc-windows-msvc": "X86_64_PC_WINDOWS_MSVC",
            "aarch64-pc-windows-msvc": "AARCH64_PC_WINDOWS_MSVC",
            "aarch64-apple-darwin": "AARCH64_APPLE_DARWIN",
        }[target]
        target_wgpu = str(Path(wgpu).resolve())
        env[f"CARROT_WGPU_LIBRARY_{target_key}"] = target_wgpu
        env["CARROT_WGPU_LIBRARY"] = target_wgpu
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        work = Path(temp).resolve()
        package = work / f"scene-{target}.zip"
        receipt, manifest = make(sprout, project, package, target=target, env=env, engine=engine)
        assert manifest["target"] == receipt["target"] == target, (manifest["target"], receipt["target"], target)
        print(f"Cross scene {target}: {receipt['files']} files, {receipt['bytes']} bytes, entry {receipt['entry']}")
        if not emulator:
            print("Cross scene native/emulated gameplay not run; archive manifest, target and native headers verified.")
            return
        home = work / "home"
        with zipfile.ZipFile(package) as archive:
            archive.extractall(home)
            for info in archive.infolist():
                (home / info.filename).chmod(stat.S_IMODE(info.external_attr >> 16))
        entry = home / manifest["entry"]
        if target.endswith("-unknown-linux-gnu"):
            command = [str(Path(emulator).resolve()), "-L", str(Path(sysroot).resolve()), str(entry),
                       "--frames", "5", "--software"]
            if not os.environ.get("DISPLAY") and shutil.which("xvfb-run"):
                command = ["xvfb-run", "-a", "-s", "-screen 0 1280x720x24 -nolisten tcp", *command]
            elif not os.environ.get("DISPLAY") and run_scene:
                raise AssertionError("--run-scene needs DISPLAY or xvfb-run for the scene window")
            elif not os.environ.get("DISPLAY"):
                print("Scene QEMU gameplay skipped: no DISPLAY or xvfb-run; archive manifest/target verified.")
                return
            done = subprocess.run(command, cwd=home, env=bare(), capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=120)
            assert done.returncode == 0, (done.stdout[-4000:], done.stderr[-4000:])
            assert "frames," in done.stdout, done.stdout[-4000:]
            print(f"Cross scene {target} ran under QEMU: {done.stdout.strip().splitlines()[-3]}")
        else:
            print(f"Scene execution on {target} requires a machine of that system; archive verified.")


def faults(sprout):
    """What stops an export has a code, a place and advice, and leaves nothing."""
    repo = Path(__file__).resolve().parents[1]
    sample = repo / "games" / "hop-demo"

    def export(change, *words):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            project = Path(temp).resolve() / "game"
            shutil.copytree(sample, project, ignore=shutil.ignore_patterns("target", ".sprout*", "exports"))
            manifest = project / "carrot.toml"
            here = (repo / "packages").as_posix()
            manifest.write_text(manifest.read_text(encoding="utf-8").replace("../../packages", here), encoding="utf-8")
            change(project)
            package = project / "out.zip"
            command = [str(Path(sprout).resolve()), "export", "desktop", "--project-root", str(project),
                       "--output", str(package), "--json", *words]
            done = subprocess.run(command, capture_output=True, timeout=900)
            answer = json.loads(done.stdout)
            left = [f.name for f in project.iterdir() if f.is_file()]
            if done.returncode == 0:
                return answer, inspect(package)
            assert not package.exists() and not any(n.endswith((".tmp", ".zip")) for n in left), left
            assert answer["code"] and answer["message"] and answer["suggestion"], answer
            return answer, None

    def write(name, text):
        return lambda project: (project / name).write_text(text, encoding="utf-8")

    def settings(**new):
        def change(project):
            file = project / "game.sprout.json"
            file.write_text(json.dumps(json.loads(file.read_text(encoding="utf-8")) | new), encoding="utf-8")
        return change

    def codeless(project):
        shutil.rmtree(project / "src")
        (project / "carrot.toml").unlink()

    for name, change, code, word in [
        ("settings that are not JSON", write("game.sprout.json", "{"), "export_settings", ""),
        ("no title", settings(title=" "), "export_settings", "title"),
        ("an icon that is not there", settings(icon="none.png"), "export_icon", "none.png"),
        ("an icon that is no picture", lambda p: (write("bad.png", "x")(p), settings(icon="bad.png")(p)),
         "export_icon", "bad.png"),
        ("a broken scene", write("scene.sprout.json", "{"), "export_scene", ""),
        ("code that does not compile", write("src/hop.ct", "fn broken( {"), "export_build", "hop.ct"),
    ]:
        answer, _ = export(change)
        assert answer.get("code") == code and word in json.dumps(answer), (name, answer)
        print(f"{name}: {answer['message'].splitlines()[0]}")
    answer, manifest = export(codeless, "--engine", str(repo))
    assert manifest, answer
    print("A project without code exports too.")



def project_member(path):
    """Unwrap only the export container, not the project's own data folder."""
    if path.startswith("data/"):
        return path.removeprefix("data/")
    _, inside_app, project_file = path.partition(".app/Contents/Resources/data/")
    return project_file if inside_app else None


def media_selection(sprout, pack=False):
    """Use the true desktop CLI; optionally build and read its resulting ZIP."""
    repo = Path(__file__).resolve().parents[1]
    source = repo / "games" / "room-demo"
    sprout = Path(sprout).resolve()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        game = Path(temp).resolve() / "room"
        shutil.copytree(source, game, ignore=shutil.ignore_patterns("target", "exports", ".sprout*"))
        manifest = game / "carrot.toml"
        manifest.write_text(manifest.read_text(encoding="utf-8").replace("../../packages", (repo / "packages").as_posix()),
                            encoding="utf-8")
        for file in ("sprout-test-dynamic.png", "sprout-test-unused.png"):
            shutil.copyfile(game / "art/bricks.png", game / "art" / file)
        model = "art/sprout-test-runtime.gltf"
        buffer = "art/sprout-test-runtime.bin"
        (game / model).write_text(json.dumps({"asset": {"version": "2.0"},
                                               "buffers": [{"uri": Path(buffer).name, "byteLength": 4}]}),
                                  encoding="utf-8")
        (game / buffer).write_bytes(b"buf!")
        (game / "data").mkdir(exist_ok=True)
        (game / "data/sprout-test-runtime.txt").write_text("Kept even without an authored reference.", encoding="utf-8")
        cmd = [str(sprout), "export", "desktop", "--project-root", str(game), "--json"]
        keep = "art/sprout-test-dynamic.png"
        unused = "art/sprout-test-unused.png"
        required = {keep, model, buffer, "art/bricks.png", "art/crate.glb", "data/sprout-test-runtime.txt"}

        def call(*args, expected=0, timeout=30):
            result = subprocess.run([*cmd, *args], capture_output=True, timeout=timeout)
            assert result.returncode == expected, (result.stdout, result.stderr)
            return json.loads(result.stdout)

        default = call("--list-media")
        assert {keep, unused} <= set(default["unreferenced_media"]), default
        assert {keep, unused, model, buffer} <= set(default["files"]) and not default["omitted_media"], default
        pruned_model = call("--list-media", "--omit-unreferenced-media")
        assert model in pruned_model["omitted_media"] and buffer not in pruned_model["files"], pruned_model
        options = ["--omit-unreferenced-media", "--file", keep, "--file", model]
        slim = call("--list-media", *options)
        assert required <= set(slim["files"]), slim
        assert unused in slim["unreferenced_media"] and unused in slim["omitted_media"], slim
        assert unused not in slim["files"] and keep not in slim["unreferenced_media"], slim
        assert not slim["missing"], slim
        assert not (game / "target").exists() and not list(game.rglob("*.zip")), "listing must not build or write a ZIP"
        bad = call("--list-media", "--output", "plan.zip", expected=2)
        assert bad["code"] == "usage", bad
        if pack:
            archive = game / "trimmed.zip"
            receipt = call("--output", str(archive), *options, timeout=1500)
            assert receipt["omitted_media"] == slim["omitted_media"], receipt
            contents = inspect(archive)["files"]
            names = {project_member(row["path"]) for row in contents}
            assert required <= names and unused not in names, names
    print("Scene media plan retained the model, material, dynamic keep-list and data; omitted only unreferenced media."
          + (" Verified in the packaged archive." if pack else ""))

def windows_keys(process, title):
    import ctypes
    from ctypes import wintypes

    user = ctypes.WinDLL("user32", use_last_error=True)

    class Key(ctypes.Structure):
        _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

    class Any(ctypes.Union):
        _fields_ = [("key", Key), ("room", ctypes.c_byte * 32)]

    class Event(ctypes.Structure):
        _fields_ = [("kind", wintypes.DWORD), ("of", Any)]

    user.FindWindowW.restype = wintypes.HWND
    user.GetForegroundWindow.restype = wintypes.HWND
    window = None
    while window is None and process.poll() is None:
        window = user.FindWindowW(None, title)
        time.sleep(0.1)

    def press(vk, up):
        # Keys go to the window in front: never to another program.
        user.SetForegroundWindow(wintypes.HWND(window))
        if user.GetForegroundWindow() != window and not up:
            return False
        event = Event(kind=1)
        event.of.key = Key(vk, user.MapVirtualKeyW(vk, 0), 2 if up else 0, 0, 0)
        return user.SendInput(1, ctypes.byref(event), ctypes.sizeof(event)) == 1

    time.sleep(1)
    while process.poll() is None:
        if press(0x44, False):
            time.sleep(0.4)
            press(0x44, True)
        time.sleep(0.1)


def linux_keys(process, title):
    found = ""
    while not found and process.poll() is None:
        found = subprocess.run(["xdotool", "search", "--name", title], capture_output=True, text=True).stdout.strip()
        time.sleep(0.1)
    time.sleep(1)
    while process.poll() is None:
        window = found.split()[-1]
        # Without a window manager nobody else gives the window its focus.
        subprocess.run(["xdotool", "windowfocus", window], capture_output=True)
        subprocess.run(["xdotool", "keydown", "d", "sleep", "0.4", "keyup", "d"], capture_output=True)
        time.sleep(0.1)


def mac_keys(process, title):
    time.sleep(2)
    while process.poll() is None:
        tried = subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 2'],
                               capture_output=True, text=True, timeout=30)
        if tried.returncode:
            print("macOS does not let this program press keys:", tried.stderr.strip())
            return
        time.sleep(0.3)


def bare():
    """An environment that knows nothing of Carrot or Sprout."""
    keep = ["SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "TEMP", "TMP", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "HOME",
            "USER", "DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR", "LANG", "TMPDIR"]
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    root = os.environ.get("SYSTEMROOT", "C:\\Windows")
    env["PATH"] = f"{root}\\System32;{root}" if os.name == "nt" else "/usr/bin:/bin"
    return env


def play(entry, title, frames, picture, keys, software=False):
    env = bare()
    if os.name == "nt":
        # Settings and saves of this check go to a place of their own.
        for name in ["APPDATA", "LOCALAPPDATA"]:
            env[name] = str(entry.parent.parent)
    command = [str(entry), "--frames", str(frames)] + (["--picture", str(picture)] if picture else []) + ["--software"] * software
    # Another folder, because players do not start a game from its own.
    process = subprocess.Popen(command, cwd=tempfile.gettempdir(), env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if keys:
        fingers = {"win32": windows_keys, "darwin": mac_keys}.get(sys.platform, linux_keys)
        threading.Thread(target=fingers, args=(process, title), daemon=True).start()
    try:
        out, err = process.communicate(timeout=frames / 60 * 4 + 60)
    except subprocess.TimeoutExpired:
        process.kill()
        out, err = process.communicate()
        raise AssertionError(f"the game did not end\n{out}\n{err}") from None
    return process.returncode, out, err


def run(package, picture, frames, need_keys, need_sound, software=False):
    manifest = inspect(package)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        home = Path(temp).resolve() / "a new folder"
        with zipfile.ZipFile(package) as z:
            z.extractall(home)
            for info in z.infolist():
                if os.name != "nt":
                    (home / info.filename).chmod(stat.S_IMODE(info.external_attr >> 16))
        entry = home / manifest["entry"]
        shot = Path(picture).resolve() if picture else home / "shot.png"
        shot.unlink(missing_ok=True)
        code, out, err = play(entry, manifest["title"], frames, shot, True, software)
        print(out + err)
        assert code == 0, f"the game ended with {code}"
        assert shot.stat().st_size > 1000
        heard = int(re.search(r"(\d+) keys heard", out).group(1))
        assert heard > 0 or not need_keys, "the game heard no key"
        assert not need_sound or "a device plays" in out, "the game is silent"
        # A package that lost its files says so and does not hang.
        data = next(p for p in home.rglob("data") if p.is_dir())
        data.rename(data.with_name("lost"))
        code, out, err = play(entry, manifest["title"], 10, None, False)
        assert code == 1 and "data" in err, (code, out, err)
    print(f"{manifest['title']} {manifest['release']} plays from its package alone.")


# What a screen reader does: find a control by its kind and name, press it, set
# it, and read what is there now.
READER = r"""
param([int]$Game)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$A = [System.Windows.Automation.AutomationElement]
$all = [System.Windows.Automation.Condition]::TrueCondition
$end = (Get-Date).AddSeconds(45)
function Rows {
    $p = Get-Process -Id $Game
    if ($p.MainWindowHandle -eq 0) { return @() }
    foreach ($n in $A::FromHandle($p.MainWindowHandle).FindAll('Descendants', $all)) {
        try { [pscustomobject]@{ Kind = $n.Current.ControlType.ProgrammaticName -replace 'ControlType.', ''; Name = $n.Current.Name; Node = $n } }
        catch [System.Windows.Automation.ElementNotAvailableException] { }
    }
}
function Wait-For($kind, $name) {
    while ((Get-Date) -lt $end) {
        $hit = @(Rows | Where-Object { $_.Kind -eq $kind -and $_.Name -eq $name })
        if ($hit.Count) { return $hit[0].Node }
        Start-Sleep -Milliseconds 100
    }
    throw "no $kind called '$name'; there are: " + ((Rows | ForEach-Object { "$($_.Kind) '$($_.Name)'" }) -join ', ')
}
function Gone($name) {
    while ((Get-Date) -lt $end) {
        if (-not @(Rows | Where-Object { $_.Name -eq $name }).Count) { return }
        Start-Sleep -Milliseconds 100
    }
    throw "'$name' is hidden and can still be read"
}
function Press($name) { (Wait-For Button $name).GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke(); "pressed '$name'" }
function Value($node) { $node.GetCurrentPattern([System.Windows.Automation.RangeValuePattern]::Pattern) }
[void](Wait-For Image 'Young seedling')
[void](Wait-For Text 'Seeds: 0')
Press 'Start growing seeds'
Gone 'Start growing seeds'
Gone 'Young seedling'
Press 'Harvest a seed'
[void](Wait-For Text 'Seeds: 1')
$full = (Value (Wait-For ProgressBar 'Basket fullness')).Current.Value
if ($full -le 0) { throw "the basket stays at $full" }
Press 'Pause'
Gone 'Harvest a seed'
$level = Value (Wait-For Slider 'Sample level')
$level.SetValue($level.Current.Minimum + 0.5 * ($level.Current.Maximum - $level.Current.Minimum))
[void](Wait-For Text 'Level: 50%')
Press 'Resume'
[void](Wait-For Button 'Harvest a seed')
Gone 'Sample level'
'every name was read, and every press and the slider arrived'
"""


def names(package):
    assert sys.platform == "win32", "this check reads the window through Windows UI Automation"
    manifest = inspect(package)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        home = Path(temp).resolve() / "game"
        with zipfile.ZipFile(package) as z:
            z.extractall(home)
        script = Path(temp) / "reader.ps1"
        script.write_text(READER, encoding="utf-8")
        env = bare()
        env["APPDATA"] = env["LOCALAPPDATA"] = str(home.parent)
        game = subprocess.Popen([str(home / manifest["entry"]), "--software"], cwd=temp, env=env)
        try:
            read = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
                                   "-Game", str(game.pid)], capture_output=True, text=True, timeout=90)
            print(read.stdout + read.stderr)
            assert read.returncode == 0, "a screen reader cannot play this game"
            assert game.poll() is None, f"the game ended with {game.returncode}"
        finally:
            game.kill()
            game.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    jobs = parser.add_subparsers(dest="job", required=True)
    one = jobs.add_parser("make")
    one.add_argument("sprout")
    one.add_argument("project")
    one.add_argument("package")
    three = jobs.add_parser("faults")
    three.add_argument("sprout")
    two = jobs.add_parser("run")
    two.add_argument("package")
    two.add_argument("--picture")
    two.add_argument("--frames", type=int, default=300)
    two.add_argument("--need-keys", action="store_true")
    two.add_argument("--need-sound", action="store_true")
    two.add_argument("--software", action="store_true", help="draw on the processor, as without a graphics card")
    media = jobs.add_parser("media")
    media.add_argument("sprout")
    media.add_argument("--pack", action="store_true", help="also export and inspect the resulting ZIP")
    cross_job = jobs.add_parser("cross")
    cross_job.add_argument("sprout")
    cross_job.add_argument("project")
    cross_job.add_argument("target")
    cross_job.add_argument("--wgpu", help="graphics library built for the selected target")
    cross_job.add_argument("--engine", help="Sprout source root for a project without code")
    cross_job.add_argument("--emulator", help="optional qemu user-mode executable for Linux gameplay")
    cross_job.add_argument("--sysroot", help="guest loader prefix used with --emulator")
    cross_job.add_argument("--run-scene", action="store_true", help="require QEMU scene gameplay, not just archive verification")
    linux = jobs.add_parser("linux-floor")
    linux.add_argument("package")
    linux.add_argument("--at-most", type=glibc_version, help="fail if the bundle needs newer glibc symbols")
    four = jobs.add_parser("names")
    four.add_argument("package")
    a = parser.parse_args()
    if a.job == "make":
        make(a.sprout, a.project, a.package)
    elif a.job == "faults":
        faults(a.sprout)
    elif a.job == "media":
        media_selection(a.sprout, a.pack)
    elif a.job == "cross":
        try:
            cross(a.sprout, a.project, a.target, a.wgpu, a.engine, a.emulator, a.sysroot, a.run_scene)
        except (ValueError, AssertionError, OSError, subprocess.CalledProcessError) as e:
            parser.exit(1, f"cross: {e}\n")
    elif a.job == "linux-floor":
        try:
            linux_floor(a.package, a.at_most)
        except (ValueError, OSError, subprocess.CalledProcessError) as e:
            parser.exit(1, f"linux-floor: {e}\n")
    elif a.job == "names":
        names(a.package)
    else:
        run(a.package, a.picture, a.frames, a.need_keys, a.need_sound, a.software)
