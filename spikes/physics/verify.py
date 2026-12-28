#!/usr/bin/env python3
"""Build the pinned native bridge and exercise the real Carrot caller; no pip dependencies."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent


def run(*args, env=None, cwd=HERE):
    print("+", subprocess.list2cmdline([str(x) for x in args]), flush=True)
    subprocess.run([str(x) for x in args], cwd=cwd, env=env, check=True)


def cmake_build(cmake, build, archive, jobs, *options, tests=True):
    stage = build / "stage"
    args = [cmake, "-S", HERE, "-B", build, "-DCMAKE_BUILD_TYPE=Release",
            f"-DBUILD_TESTING={'ON' if tests else 'OFF'}", *options]
    if archive:
        args.append(f"-DSPROUT_JOLT_ARCHIVE={archive.resolve().as_posix()}")
    run(*args)
    run(cmake, "--build", build, "--config", "Release", "--parallel", jobs)
    if tests:
        ctest = Path(cmake).with_name("ctest" + (".exe" if os.name == "nt" else ""))
        run(ctest, "--test-dir", build, "-C", "Release", "--output-on-failure")
    run(cmake, "--install", build, "--config", "Release", "--prefix", stage)
    return stage / "lib"


def resolved(executable):
    path = shutil.which(str(executable))
    if not path:
        raise SystemExit(f"required executable not found: {executable}")
    return Path(path).resolve()


def prepend(env, name, value):
    env[name] = str(value) + (os.pathsep + env[name] if env.get(name) else "")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--carrot", default=os.environ.get("CARROT", "carrot"))
    parser.add_argument("--cmake", default="cmake")
    parser.add_argument("--archive", type=Path, help="offline copy of pinned Jolt .tar.gz")
    parser.add_argument("--build-dir", type=Path, default=HERE / "build" / "desktop")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    carrot, cmake = resolved(args.carrot), resolved(args.cmake)
    libdir = cmake_build(cmake, args.build_dir.resolve(), args.archive, args.jobs)
    env = os.environ.copy()
    # Search for static archives only at link time. Nothing depends on a local DLL path.
    prepend(env, "LIBRARY_PATH", libdir)
    prepend(env, "LIB", libdir)
    run(carrot, "fmt", "--check", ".", env=env)
    run(carrot, "fmt", "--check", "mobile/probe.ct", env=env)
    run(carrot, "check", ".", "--tests", env=env)
    run(carrot, "lint", ".", env=env)
    for profile in ([], ["--release"]):
        run(carrot, "test", ".", *profile, env=env)
        run(carrot, "run", ".", *profile, env=env)


if __name__ == "__main__":
    main()
