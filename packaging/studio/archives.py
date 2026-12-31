"""Seed the installed compiler's ordinary, read-only library cache.

Carrot keys path packages by source identity, including their file names.
Names beneath CARROT_PACKAGES are portable, so the installed engine mirror
lives at packages/sprout-sdk within the compiler's package root. The game's
actual package dependency remains a normal Carrot path dependency.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

PORTABLE_ENGINE = Path("toolchain/packages/sprout-sdk")
STORE = Path("toolchain/bin/lib/carrot")
MANIFEST = STORE / "sprout-archives.json"
INSTALL = Path("sprout-install.json")
PROFILES = ("dev", "release")
# Options that change Carrot's archive key or whether archives may be linked at
# all. The shipped cache contains only ordinary dev/release builds; anything
# else must fall back to source instead of reusing an artifact made elsewhere.
FLAGS = {
    "debug": False,
    "sanitize": [],
    "targetCpu": "generic",
    "checkingAllocator": False,
    "packageFlags": False,
    "directArchives": False,
}
TRIPLES = {
    "linux-x64": "x86_64-unknown-linux-gnu",
    "macos-arm64": "aarch64-apple-darwin",
    "windows-x64": "x86_64-pc-windows-msvc",
}
MEMBER = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*-[0-9a-f]{16}(?:-[0-9a-f]{8})?\.(?:ctlib|code|a|lib)")
CONSTANTS = re.compile(r"std-[0-9a-f]{16}\.bstd")


def digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def compiler_at(root: Path) -> Path:
    return root / "toolchain/bin" / ("carrot.exe" if os.name == "nt" else "carrot")


def library_extension() -> str:
    return {"darwin": ".dylib", "win32": ".dll"}.get(sys.platform, ".so")


def archive_env(root: Path, home: Path, source_env=None) -> dict[str, str]:
    """Isolate the cold build; don't bring local profile or cache overrides."""
    env = {k: v for k, v in (os.environ if source_env is None else source_env).items()
           if not k.startswith(("CARROT_", "SPROUT_"))}
    env.update(CARROT_HOME=str(home), CARROT_PACKAGES=str(root / "toolchain/packages"),
               CARROT_BIN=str(compiler_at(root)), CARROT_JOBS="2", CARROT_INCREMENTAL="0")
    env["PATH"] = str(compiler_at(root).parent) + os.pathsep + env.get("PATH", "")
    lib = str(root / "lib")
    env["LIBRARY_PATH"] = lib + (os.pathsep + env["LIBRARY_PATH"] if env.get("LIBRARY_PATH") else "")
    if os.name == "nt":
        if env.get("LIB"):
            env["LIB"] = lib + os.pathsep + env["LIB"]
        else:
            # Do not suppress the compiler's Windows SDK discovery.
            env["LINK"] = f'/LIBPATH:"{lib}" ' + env.get("LINK", "")
    return env


def run_build(root: Path, game: Path, profile: str, output: Path, env: dict[str, str]):
    began = time.monotonic()
    process = subprocess.run(
        [compiler_at(root), "build", game, "--offline", "--profile", profile, "-v", "-o", output],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900, env=env,
    )
    if process.returncode:
        raise ValueError(f"{profile} archive build failed: {process.stderr[-5000:]}\n{process.stdout[-1500:]}")
    return round(time.monotonic() - began, 3), process.stderr


def file_record(root: Path, relative: Path) -> dict:
    src = root / relative
    if not src.is_file() or src.is_symlink():
        raise ValueError(f"not a regular library archive: {relative}")
    return {"file": relative.as_posix(), "bytes": src.stat().st_size, "sha256": digest(src)}


def seed(root: Path, info: dict, native_env=None):
    """Populate only a new staging directory, using the shipped compiler itself."""
    compiler = compiler_at(root)
    compiler_hash = digest(compiler)
    store = root / STORE
    store.mkdir(parents=True, exist_ok=False)
    # This is Carrot's documented relocatable compiler identity record. Write
    # it BEFORE priming so the compiler generates the installation's keys.
    (store / "compiler").write_text(f"{compiler.stat().st_size} {compiler_hash}\n", encoding="ascii")
    home = root / PORTABLE_ENGINE
    if not (home / "packages/game/carrot.toml").is_file():
        raise ValueError("the relocatable engine source is not staged")
    rows = []
    with tempfile.TemporaryDirectory(prefix="sprout-libraries-") as temp:
        temp = Path(temp)
        env = archive_env(root, temp / "cache", native_env)
        primer = temp / "seed"
        (primer / "src").mkdir(parents=True)
        # Match the dependency chain of a new Mover. The independent game code
        # of the primer is never included in the persistent cache.
        path = json.dumps((home / "packages/game").as_posix(), ensure_ascii=False)
        (primer / "carrot.toml").write_text(
            '[package]\nname = "sprout_sdk_seed"\nversion = "0.1.0"\nedition = "2027"\n'
            '[lib]\nkind = "shared"\n[dependencies]\n'
            f'sprout_game = {{ path = {path} }}\n', encoding="utf-8",
        )
        (primer / "src/lib.ct").write_text(
            "priv use sprout_game.App\nc fn sprout_sdk_seed(): i32 {\n"
            "    let _ = App.new()\n    1\n}\n", encoding="utf-8",
        )
        ext = library_extension()
        for profile in PROFILES:
            seconds, _ = run_build(root, primer, profile, temp / (profile + ext), env)
            print(f"Seeded {profile} engine libraries in {seconds:.3f}s.", flush=True)
        # Do not publish arbitrary contents of CARROT_HOME. Only Carrot's
        # recognized checked states, code metadata and native archives.
        std = temp / "cache/cache/std"
        for src in sorted(std.glob("*.bstd")) + sorted((std / "libraries").glob("*")):
            if not (src.is_file() and not src.is_symlink()):
                continue
            if (src.parent == std and not CONSTANTS.fullmatch(src.name)) or (
                src.parent != std and not MEMBER.fullmatch(src.name)
            ):
                continue
            relative = STORE / src.relative_to(std)
            dest = root / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            rows.append(file_record(root, relative))
    names = [Path(row["file"]).name for row in rows]
    if not any(n.startswith("sprout_game-") and n.endswith(".ctlib") for n in names) or not any(
        n.startswith("sprout_game-") and n.endswith((".a", ".lib")) for n in names
    ):
        raise ValueError("Carrot did not produce both checked and compiled sprout_game libraries")
    manifest = {
        "schema": 1, "engineCommit": info["engineCommit"], "engineVersion": info["version"],
        "compilerCommit": info["compilerCommit"], "compilerSha256": compiler_hash,
        "llvmVersion": info["llvmVersion"], "target": TRIPLES[info["platform"]],
        "profiles": list(PROFILES), "flags": dict(FLAGS), "files": rows,
    }
    (root / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Staged {len(rows)} checked/compiled library files.", flush=True)


def finalize(root: Path, native_env=None):
    """Prime only after executable relocation and any platform signing.

    Signing changes the compiler's content identity. The archive cache must
    derive from the final compiler, rather than relabeling old cache entries.
    """
    install = root / INSTALL
    info = json.loads(install.read_text(encoding="utf-8"))
    if not info.get("seedEngineLibraryArchives"):
        if info.get("engineLibraryArchives"):
            verify(root, info)
        return
    seed(root, info, native_env)
    verify(root, info)
    del info["seedEngineLibraryArchives"]
    info["engineLibraryArchives"] = True
    install.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")


def verify(root: Path, info: dict) -> dict:
    """Check the shipping receipt, not just the presence of cache filenames."""
    try:
        manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("missing or unreadable library archive receipt") from error
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
        raise ValueError("invalid library archive receipt")
    if (manifest.get("schema"), manifest.get("engineCommit"), manifest.get("engineVersion"),
        manifest.get("compilerCommit"), manifest.get("llvmVersion"), manifest.get("target"),
        manifest.get("profiles"), manifest.get("flags")
    ) != (1, info["engineCommit"], info["version"], info["compilerCommit"], info["llvmVersion"],
          TRIPLES[info["platform"]], list(PROFILES), FLAGS):
        raise ValueError("the library archive receipt does not match the installed SDK")
    compiler = compiler_at(root)
    try:
        compiler_hash = digest(compiler)
        recorded = (root / STORE / "compiler").read_text(encoding="ascii").strip()
    except OSError as error:
        raise ValueError("missing compiler identity for library archives") from error
    if manifest.get("compilerSha256") != compiler_hash or recorded != f"{compiler.stat().st_size} {compiler_hash}":
        raise ValueError("library archives belong to a different compiler binary")
    expected = {}
    for row in manifest["files"]:
        if not isinstance(row, dict) or not isinstance(row.get("file"), str):
            raise ValueError("invalid library archive receipt entry")
        path = Path(row["file"])
        if not (
            (path.parent == STORE and CONSTANTS.fullmatch(path.name))
            or (path.parent == STORE / "libraries" and MEMBER.fullmatch(path.name))
        ) or path in expected:
            raise ValueError("unexpected or duplicate archive path")
        expected[path] = row
        if file_record(root, path) != row:
            raise ValueError(f"changed SDK library file: {path.name}")
    try:
        actual = {p.relative_to(root) for p in (root / STORE / "libraries").iterdir()}
        actual |= {p.relative_to(root) for p in (root / STORE).glob("*.bstd")}
    except OSError as error:
        raise ValueError("missing SDK library directory") from error
    if (actual != expected.keys()
            or not any(p.name.startswith("sprout_game-") and p.suffix == ".ctlib" for p in actual)
            or not any(p.name.startswith("sprout_game-") and p.suffix in (".a", ".lib") for p in actual)):
        raise ValueError("the SDK library file set differs from its receipt")
    return manifest


def qualify(root: Path, info: dict, game: Path, temp: Path, native_env=None) -> dict:
    """Compare cold offline builds of this same installed generated game.

    The test uses an independent build output/home for each case. On Unix a
    transparent driver wrapper records which shipped archives went into the
    actual link, not merely which files were installed.
    """
    manifest = verify(root, info)
    home = temp / "archive-cold-home"
    env = archive_env(root, home, native_env)
    env["CARROT_TARGET_DIR"] = str(temp / "archive-cold-target")
    link_log = temp / "archive-links.jsonl"
    if os.name != "nt":
        real_cc = (native_env or os.environ).get("CARROT_CC") or shutil.which("cc")
        if not real_cc:
            raise ValueError("the archive smoke needs a native C linker driver")
        wrapper = temp / "cc"
        wrapper.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            "with open(os.environ['SPROUT_ARCHIVE_LINK_LOG'], 'a', encoding='utf-8') as out:\n"
            "    print(json.dumps(sys.argv[1:]), file=out)\n"
            "cc = os.environ['SPROUT_ARCHIVE_REAL_CC']\n"
            "os.execv(cc, [cc, *sys.argv[1:]])\n",
            encoding="utf-8",
        )
        wrapper.chmod(0o755)
        env.update(CARROT_CC=str(wrapper), SPROUT_ARCHIVE_REAL_CC=str(Path(shutil.which(real_cc) or real_cc).resolve()),
                   SPROUT_ARCHIVE_LINK_LOG=str(link_log))
    optimized, trace = run_build(root, game, "dev", temp / ("cached" + library_extension()), env)
    regenerated = list(home.glob("cache/std/libraries/sprout_*"))
    if regenerated or re.search(r"^phase library code `sprout_", trace, re.M):
        raise ValueError("installed libraries were not used by a cold game build:\n" + trace[-3500:])
    shipped = {str((root / r["file"]).resolve()): r["file"] for r in manifest["files"]
               if Path(r["file"]).suffix in (".a", ".lib")}
    linked = set()
    if link_log.exists():
        for line in link_log.read_text(encoding="utf-8").splitlines():
            for arg in json.loads(line):
                if arg.endswith((".a", ".lib")):
                    installed = shipped.get(str(Path(arg).resolve()))
                    if installed:
                        linked.add(installed)
        if not any(Path(p).name.startswith("sprout_game-") for p in linked):
            raise ValueError("the native game link did not name the installed sprout_game archive")
    elif os.name != "nt":
        raise ValueError("the game never invoked the native link driver")
    else:
        checked = re.search(r"check bodies .*?[1-9]\d* cached", trace)
        if not checked:
            raise ValueError("could not observe reused checked bodies in the Windows game build:\n" + trace[-3500:])
    source_env = archive_env(root, temp / "source-cold-home", native_env)
    source_env.update(CARROT_TARGET_DIR=str(temp / "source-cold-target"),
                      CARROT_NO_STD_ROUND="1", CARROT_NO_LIBRARY_CODE="1")
    original, source_trace = run_build(root, game, "dev", temp / ("source" + library_extension()), source_env)
    # A before/after receipt is informative even on variable-speed hosted
    # runners. Source equivalence is the independent executed stage gate.
    answer = {"profile": "dev", "shippedArchiveSeconds": optimized, "sourceSeconds": original,
              "linkedInstalledArchives": sorted(linked), "regeneratedEngineArchives": len(regenerated),
              "buildPhases": trace.splitlines(), "sourcePhases": source_trace.splitlines()}
    print("Cold installed game build: " + json.dumps(answer), flush=True)
    return answer


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=finalize.__doc__)
    parser.add_argument("sdk", type=Path)
    finalize(parser.parse_args().sdk.resolve())
