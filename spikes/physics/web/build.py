#!/usr/bin/env python3
"""Compile the pinned Jolt and the C bridge for a page, and run Carrot's boxes there.

Carrot links freestanding WebAssembly objects: no C++ library, no exceptions and
no code that runs before main. So Jolt is compiled against the headers of the WASI
SDK alone, support.cpp supplies the few functions it needs, and its static data
moves into one function, which the bridge calls first."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request

HERE = Path(__file__).resolve().parent
SPIKE = HERE.parent
ROOT = SPIKE.parents[1]
PIN = (ROOT / "cmake/SproutJolt.cmake").read_text(encoding="utf-8")
URL = re.search(r'"(https://codeload[^"]+)"', PIN)[1]
SHA256 = re.search(r"SHA256=([0-9a-f]{64})", PIN)[1]
EXPECTED = [  # tick, sleeping boxes, and the range of the lowest center
    (0, 0, 4.0, 4.0), (20, 0, 3.4, 3.5), (60, 0, 0.44, 4.0), (120, 8, 0.44, 0.56), (240, 8, 0.44, 0.56)]


def jolt(archive, build):
    """The pinned source, from a local copy or the network; the hash is checked either way."""
    data = archive.read_bytes() if archive else urllib.request.urlopen(URL, timeout=120).read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise SystemExit("the Jolt archive does not have the pinned SHA-256")
    source = build / "source"
    shutil.rmtree(source, ignore_errors=True)
    source.mkdir(parents=True)
    packed = build / "jolt.tar.gz"
    packed.write_bytes(data)
    with tarfile.open(packed) as tar:
        tar.extractall(source, filter="data")
    [root] = source.iterdir()
    return root


def compile_one(path, name, objects, clang, flags):
    """Compile a file and return its function of static initializers, if it has any."""
    text, out = objects / f"{name}.ll", objects / f"{name}.o"
    subprocess.run([clang, *flags, "-S", "-emit-llvm", str(path), "-o", str(text)], check=True)
    code, start = text.read_text(encoding="utf-8"), None
    if "@llvm.global_dtors" in code:
        raise SystemExit(f"{path.name}: static destructors have no place in a page")
    found = re.search(r"^@llvm\.global_ctors = appending global \[(\d+) x .*$", code, re.M)
    if found:
        calls = re.findall(r'i32 (\d+), ptr (@"?[\w.$]+"?), ptr', found[0])
        if len(calls) != int(found[1]):
            raise SystemExit(f"{path.name}: unreadable static initializers: {found[0]}")
        start = f"sprout_static_{name}"
        body = "".join(f"  call void {f}()\n" for _, f in sorted(calls, key=lambda c: int(c[0])))
        code = code.replace(found[0] + "\n", "") + f"\ndefine hidden void @{start}() {{\n{body}  ret void\n}}\n"
        text.write_text(code, encoding="utf-8")
    subprocess.run([clang, "--target=wasm32-unknown-unknown", "-O2", "-w", "-c", str(text), "-o", str(out)], check=True)
    return start


def reached(nm, objects, first):
    """The objects that `first` needs, directly or through another one."""
    listed = subprocess.run([nm, "--print-file-name", *(str(p) for p in sorted(objects.glob("*.o")))],
                            check=True, stdout=subprocess.PIPE, text=True).stdout
    defined, needed = {}, {}
    for file, kind, symbol in re.findall(r"^(.+?\.o): *(?:[0-9a-f]+)? *(\w) (\S+)$", listed, re.M):
        name = Path(file).stem
        if kind == "U":
            needed.setdefault(name, set()).add(symbol)
        elif kind in "TDBRVW":
            defined.setdefault(symbol, name)
    seen, todo = {first}, [first]
    while todo:
        for symbol in needed.get(todo.pop(), ()):
            owner = defined.get(symbol)
            if owner and owner not in seen:
                seen.add(owner)
                todo.append(owner)
    return seen


def library(source, build, llvm, sysroot, jobs):
    objects = build / "objects"
    shutil.rmtree(objects, ignore_errors=True)
    objects.mkdir(parents=True)
    clang = shutil.which("clang++", path=llvm)
    if not clang:
        raise SystemExit("clang++ not found; pass --sdk or --llvm-bin")
    flags = ["--target=wasm32-wasip1", f"--sysroot={sysroot}",
             "-std=c++17", "-O2", "-DNDEBUG", "-DJPH_CROSS_PLATFORM_DETERMINISTIC", "-DJPH_PLATFORM_WASM",
             "-ffp-contract=off", "-fno-exceptions", "-fno-rtti", "-fno-threadsafe-statics",
             "-fvisibility=hidden", "-w", "-I", str(source), "-include", str(HERE / "prefix.h")]
    # Threads and Jolt's own file format stay out; support.cpp has its own Memory.cpp.
    files = [p for p in sorted((source / "Jolt").rglob("*.cpp"))
             if p.name not in ("JobSystemThreadPool.cpp", "Memory.cpp") and p.parent.name != "ObjectStream"]
    files += [SPIKE / "native/sprout_jolt.cpp", HERE / "support.cpp"]
    names = [re.sub(r"\W", "_", p.stem) for p in files]
    if len(set(names)) != len(names):
        raise SystemExit("two source files share a name")
    with ThreadPoolExecutor(jobs) as pool:
        starts = dict(zip(names, pool.map(lambda f: compile_one(*f, objects, clang, flags), zip(files, names))))
    # Only what the bridge uses: initializing the rest would link it, streams and all.
    used = sorted(reached(shutil.which("llvm-nm", path=llvm), objects, "sprout_jolt"))
    starts = [starts[name] for name in used if starts[name]]
    statics = objects / "statics.cpp"
    statics.write_text('extern "C" {\n' + "".join(f"void {s}();\n" for s in starts) +
                       "void sprout_web_statics() {\n    static bool done;\n    if (done) return;\n    done = true;\n" +
                       "".join(f"    {s}();\n" for s in starts) + "}\n}\n", encoding="utf-8")
    compile_one(statics, "statics", objects, clang, flags)
    out = build / "libsprout_jolt_web.a"
    out.unlink(missing_ok=True)
    subprocess.run([shutil.which("llvm-ar", path=llvm), "rcs", str(out),
                    *(str(objects / f"{name}.o") for name in [*used, "statics"])], check=True)
    print(f"Jolt for the browser: {len(used)} of {len(files)} files, {out.stat().st_size // 1024} KiB")
    return out


def check_table(text):
    """The program's own table, with the same physical bounds on every platform."""
    rows = re.findall(r"^tick (\d+): low=([\d.]+) high=([\d.]+) sleeping=(\d+)/8$", text, re.M)
    if len(rows) != len(EXPECTED):
        raise SystemExit(f"unexpected output:\n{text}")
    for (tick, low, high, asleep), (at, sleeping, least, most) in zip(rows, EXPECTED):
        if int(tick) != at or int(asleep) != sleeping or not least <= float(low) <= most or float(high) < float(low):
            raise SystemExit(f"wrong physics at tick {tick}:\n{text}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--carrot", default=os.environ.get("CARROT", "carrot"))
    parser.add_argument("--sdk", type=Path, help="an unpacked WASI SDK, which holds both of the next two")
    parser.add_argument("--llvm-bin", help="directory of clang++ and llvm-ar (default: the search path)")
    parser.add_argument("--sysroot", type=Path, help="an unpacked WASI sysroot; only its headers are used")
    parser.add_argument("--archive", type=Path, help="offline copy of the pinned Jolt .tar.gz")
    parser.add_argument("--build-dir", type=Path, default=SPIKE / "build" / "web")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    parser.add_argument("--chromium", help="also run the page in this browser")
    parser.add_argument("--isolated-container", action="store_true", help="disposable local test environment only")
    args = parser.parse_args()
    llvm = args.llvm_bin or (str(args.sdk / "bin") if args.sdk else None)
    sysroot = args.sysroot or (args.sdk / "share/wasi-sysroot" if args.sdk else None)
    if not sysroot:
        parser.error("--sdk or --sysroot is required")
    build = args.build_dir.resolve()
    lib = library(jolt(args.archive, build), build, llvm, sysroot.resolve(), args.jobs)
    link = ["--target", "wasm32-browser", "--link-lib", str(lib)]
    for profile in ([], ["--release"]):
        ran = subprocess.run([args.carrot, "run", str(SPIKE), *link, *profile],
                             check=True, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        print(ran.stdout, end="", flush=True)
        check_table(ran.stdout)
        if args.chromium:
            browser_check = runpy.run_path(str(ROOT / "spikes/platforms/web/check.py"))["browser_check"]
            with tempfile.TemporaryDirectory(prefix="sprout-browser-jolt-", ignore_cleanup_errors=True) as temp:
                site = Path(temp) / "www"
                site.mkdir()
                subprocess.run([args.carrot, "build", str(HERE / "page.ct"), *link, *profile,
                                "-o", str(site / "boxes.wasm")], check=True)
                browser_check(site, args.chromium, args.isolated_container, Path(temp),
                              verifier=HERE / "verify.mjs", need_gpu=False)


if __name__ == "__main__":
    main()
