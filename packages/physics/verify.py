#!/usr/bin/env python3
"""Build/install the pinned Jolt bridge and exercise the real Carrot API."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent


def run(*args, env=None, cwd=HERE):
    print("+", subprocess.list2cmdline([str(x) for x in args]), flush=True)
    subprocess.run([str(x) for x in args], cwd=cwd, env=env, check=True)


def resolved(executable):
    path = shutil.which(str(executable))
    if not path:
        raise SystemExit(f"required executable not found: {executable}")
    return Path(path).resolve()


def prepend(env, name, value):
    env[name] = str(value) + (os.pathsep + env[name] if env.get(name) else "")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cmake", default="cmake")
    parser.add_argument("--carrot", default=os.environ.get("CARROT", "carrot"))
    parser.add_argument("--archive", type=Path, help="offline copy of pinned SHA-verified Jolt tarball")
    parser.add_argument("--build-dir", type=Path, default=HERE / "build" / "desktop")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--build-only", action="store_true", help="prepare and verify C archives, for workspace CI")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    cmake = resolved(args.cmake)
    build = args.build_dir.resolve()
    stage = build / "stage"
    command = [cmake, "-S", HERE, "-B", build, "-DCMAKE_BUILD_TYPE=Release"]
    if args.archive:
        command.append(f"-DSPROUT_JOLT_ARCHIVE={args.archive.resolve().as_posix()}")
    run(*command)
    run(cmake, "--build", build, "--config", "Release", "--parallel", args.jobs)
    ctest = cmake.with_name("ctest" + (".exe" if os.name == "nt" else ""))
    run(ctest, "--test-dir", build, "-C", "Release", "--output-on-failure")
    run(cmake, "--install", build, "--config", "Release", "--prefix", stage)
    libdir = stage / "lib"
    print(f"Native archives prepared: {libdir}", flush=True)
    if args.build_only:
        return
    carrot = resolved(args.carrot)
    env = os.environ.copy()
    prepend(env, "LIBRARY_PATH", libdir)
    prepend(env, "LIB", libdir)
    run(carrot, "fmt", "--check", ".", env=env)
    run(carrot, "check", ".", "--tests", env=env)
    run(carrot, "lint", ".", env=env)
    for profile in ([], ["--release"]):
        run(carrot, "test", ".", *profile, env=env)


if __name__ == "__main__":
    main()
