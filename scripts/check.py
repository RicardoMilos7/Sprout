"""Run the same Sprout gates locally and on the native CI matrix."""
import argparse
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile

from toolchain import ROOT, compiler


def workspace_packages(graph, root):
    """Require one contained manifest per declared member, never silently skip."""
    members = graph["workspace_members"]
    if not members or len(members) != len(set(members)):
        raise ValueError("empty or duplicate workspace member list")
    by_name = {}
    root = root.resolve()
    for package in graph["packages"]:
        name = package["name"]
        if name not in members:
            continue
        if name in by_name:
            raise ValueError(f"duplicate metadata package {name}")
        manifest = Path(package["manifest_path"]).resolve()
        if not manifest.is_relative_to(root) or not manifest.is_file() or manifest.name != "carrot.toml":
            raise ValueError(f"invalid workspace manifest for {name}: {manifest}")
        by_name[name] = manifest.parent
    if set(by_name) != set(members):
        raise ValueError("workspace metadata omits a declared member")
    return [by_name[name] for name in sorted(members)]


# The slowest tests to compile, slowest first, so that each share gets some of them.
HEAVY = ["editor/desktop", "games/agent-e2e", "cli", "packages/player", "packages/playtest"]


def share_of(packages, root, share):
    """The packages of share "K/N". All shares together are every package, once."""
    number, count = (int(n) for n in share.split("/"))
    if not 1 <= number <= count:
        raise ValueError(f"no share {share}")
    heavy = {root.resolve() / path: rank for rank, path in enumerate(HEAVY)}
    ordered = sorted(packages, key=lambda path: (heavy.get(path, len(heavy)), str(path)))
    return ordered[number - 1::count]


def prune_ci_cache(env):
    """Bound only dedicated, regenerable CI compiled-library caches.

    The large workspace can accumulate several GiB of cached library
    variants. Do not touch the user's default Carrot home or dependencies;
    invoke only after a package process exits, with an explicit CI budget.
    """
    budget = env.get("SPROUT_CI_CACHE_LIMIT_MIB")
    if budget is None:
        return
    if not budget.isdecimal() or int(budget) < 1:
        raise ValueError("invalid SPROUT_CI_CACHE_LIMIT_MIB")
    runner_temp = Path(env["RUNNER_TEMP"]).resolve()
    home = Path(env["CARROT_HOME"]).resolve()
    if env.get("GITHUB_ACTIONS") != "true" or home != runner_temp / "sprout-carrot-home":
        raise ValueError("refusing to prune anything outside the dedicated hosted CI cache")
    cache = home / "cache/std/libraries"
    if not cache.exists():
        return
    if cache.resolve() != cache or not cache.is_dir():
        raise ValueError("refusing to prune a redirected compiler cache")
    size = 0
    for entry in cache.rglob("*"):
        if entry.is_symlink():
            raise ValueError("refusing to prune a compiler cache with symlinks")
        if entry.is_file():
            size += entry.stat().st_size
    if size > int(budget) * 1024 * 1024:
        print(f"Pruning {size // (1024 * 1024)} MiB of regenerable compiled library variants", flush=True)
        shutil.rmtree(cache)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler")
    parser.add_argument("--profile", choices=["debug", "release"], default="debug")
    parser.add_argument("--sanitize", choices=["undefined", "address,undefined"])
    parser.add_argument("--tests-only", action="store_true",
                        help="run every member's tests (the sanitizer CI phase)")
    parser.add_argument("--jobs", type=int, default=int(os.environ.get("CARROT_JOBS", "1")),
                        help="compiler/test workers per package, default 1")
    parser.add_argument("--share", default="1/1", metavar="K/N",
                        help="check only this share of the packages; the checks of whole programs belong to the last one")
    parser.add_argument("--no-lint", action="store_true", help="another job lints, which no profile changes")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    exe, receipt = compiler(args.compiler)
    print(receipt, flush=True)
    env = dict(os.environ, CARROT_BIN=exe, CARROT_NO_VERDICT_CACHE="1",
               CARROT_JOBS=str(args.jobs))

    def run(*cmd):
        print("+", *map(str, cmd), flush=True)
        subprocess.run(cmd, check=True, cwd=ROOT, env=env)

    # One package that fails does not hide what the others would say: a hosted
    # run takes over an hour, so it reports every failure at once.
    failed = []

    def attempt(*cmd):
        try:
            run(*cmd)
        except subprocess.CalledProcessError as error:
            print(f"FAILED ({error.returncode}); going on with the rest", flush=True)
            failed.append(" ".join(map(str, cmd[1:])))

    def settle():
        if failed:
            raise SystemExit("\n".join([f"{len(failed)} package checks failed:", *failed]))

    release = ["--release"] if args.profile == "release" else []
    graph = json.loads(subprocess.check_output([exe, "metadata", ".", "--no-deps"], env=env, cwd=ROOT))
    packages = workspace_packages(graph, ROOT)
    total = len(packages)
    packages = share_of(packages, ROOT, args.share)
    print(f"Native gates cover {len(packages)} of {total} workspace packages (share {args.share}).", flush=True)
    # A single driver invocation retains analysis state across members. Give
    # every member its own bounded process so the expanded engine/editor
    # workspace doesn't accumulate compiler memory. The actual dependency
    # lock remains the same root lock, and no member/target/test is omitted.
    if not args.tests_only:
        run(sys.executable, ROOT / "scripts/unsafe_inventory.py")
        run(exe, "fmt", "--workspace", "--check")
        for package in packages:
            attempt(exe, "check", package, "--all-targets", "--locked", *release)
            if not args.no_lint:
                attempt(exe, "lint", package, "--deny-warnings")
            prune_ci_cache(env)
    sanitizer = ["--sanitize", args.sanitize] if args.sanitize else []
    for package in packages:
        attempt(exe, "test", package, "--locked", *release, *sanitizer)
        prune_ci_cache(env)
    settle()
    number, count = args.share.split("/")
    if args.tests_only or number != count:
        return
    if args.profile == "release" and not args.sanitize:
        # A named integration suite cannot silently turn green due to a typo in
        # a substring filter, and does not constrain future unrelated core APIs.
        run(exe, "test", "packages/core", "--test", "fixed_clock_alloc",
            "--locked", "--release", "--max-heap-allocs", "0")
        run(sys.executable, ROOT / "scripts/frame_allocations.py")
    # A downstream-style example catches regressions in public imports and linking.
    command = [exe, "run", "packages/core", "--example", "fixed_clock", "--locked", *release]
    actual = subprocess.check_output(command, cwd=ROOT, env=env, text=True).strip()
    if actual != "ticks 3; dropped 2; remainder 3000000 ns":
        raise SystemExit(f"unexpected fixed_clock result: {actual!r}")
    print(actual)
    demo = subprocess.check_output([exe, "run", "games/math-demo", "--locked", *release],
                                   cwd=ROOT, env=env, text=True).strip().splitlines()
    if demo != ["2D: (12, 7)", "3D: (3, 5, 1)"]:
        raise SystemExit(f"unexpected transform demo: {demo!r}")
    playback = subprocess.check_output([exe, "run", "games/replay", "--locked", *release],
                                       cwd=ROOT, env=env, text=True).strip()
    if playback != "replay matched: fixed=8, updates=5, enter=2, exit=2, x=3, rng=1235366943":
        raise SystemExit(f"unexpected headless replay: {playback!r}")
    # Verify both sides of the actual guest/host ABI and two independently
    # started processes, using only fixture-owned config/data roots.
    run(exe, "build", "games/script-demo", "--locked", *release)
    run(exe, "build", "packages/script_host", "--example", "continue_game", "--locked", *release)
    products = ROOT / "target/carrot" / args.profile
    game_library = ("sprout_script_demo.dll" if os.name == "nt" else
                    "libsprout_script_demo.dylib" if sys.platform == "darwin" else "libsprout_script_demo.so")
    game_runner = "continue_game.exe" if os.name == "nt" else "continue_game"
    run(sys.executable, ROOT / "packages/script_host/check_slots.py", products / "examples" / game_runner,
        products / "bin" / game_library)
    # Run the actual public native Jolt controller example: it asserts stair,
    # wall, jump, grounding and observed native worker calls before reporting.
    run(exe, "run", "games/physics3d-demo", "--locked", *release)
    # Exercise process isolation and real bounded pipes, not only the pure
    # state-machine tests. This uses the same pinned binary on each host.
    with tempfile.TemporaryDirectory(prefix="sprout-preview-") as tmp:
        binary = Path(tmp) / ("preview.exe" if os.name == "nt" else "preview")
        run(exe, "build", "packages/editor_play", "--bin", "sprout-preview-probe",
            "--locked", *release, "-o", binary)
        run(binary)
        # Children that end while they are written to depend on timing, so crowd the machine.
        for _ in range(3):
            crowd = [subprocess.Popen([binary, *mode], cwd=ROOT, env=env, stdout=subprocess.DEVNULL)
                     for mode in ([], ["--dead-pipe"]) for _ in range(4)]
            codes = [child.wait(timeout=120) for child in crowd]
            if any(codes):
                raise SystemExit(f"preview probes failed under load: {codes}")
        print("24 preview probes passed, eight at a time", flush=True)
        run(binary, "--games")
        run(binary, "--scripts", ROOT / "games/script-demo")
        run(sys.executable, ROOT / "packages/editor_play/check_child.py", binary)
    # Two games whose walls, slopes, crates and joints are physics components,
    # played to their end with newer code swapped in while bodies are in the air.
    for game in ("hop-demo", "room-demo"):
        run(exe, "run", "packages/script_host", "--example", "play_physics", "--locked", *release,
            "--", ROOT / "games" / game)
    if args.profile == "release" and not args.sanitize:
        run(exe, "test", "games/math-demo", "--lib", "--locked", "--release", "--max-heap-allocs", "0")


if __name__ == "__main__":
    main()
