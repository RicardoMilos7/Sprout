#!/usr/bin/env python3
"""Open and play unmodified projects supplied by the actual previous stable tag.

Only the current trusted binaries run. The old Git tree supplies authored
project data, never shell scripts or binaries. All writes are to throwaway
copies. A first release has no predecessor, not a fictional compatibility pass.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import tempfile
import tomllib

from stage import git, receipt, tracked, version

SEED = "games/script-demo"
GARDEN = "editor/demo"
SAMPLES = (GARDEN, SEED)
STABLE = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", re.ASCII)
PLAY = re.compile(r"Studio played ([1-9]\d*) objects in process ([1-9]\d*), paused, stepped one "
                  r"frame, resumed, restarted and stopped it; the edit scene is unchanged\.")
RECORD = "sprout.project.json"
# These are the only paths the current generator owns. A hand-written file
# using the same name is still authored source and must never be exempted.
GENERATED_PREFIX = {
    "src/lib.ct": b"//! Joins this game to Sprout. Written by Sprout",
    "src/sprout_conditions.ct": b"//! Checked condition names. Written by Sprout",
}


def save_report(path, data):
    """Leave a readable checkpoint if a release worker dies in a long build."""
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_suffix(path.suffix + ".tmp")
    pending.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    pending.replace(path)


def git_text(repo, *args):
    return git(repo, *args).decode("utf-8").strip()


def package_version(repo, rev):
    return version(tomllib.loads(git_text(repo, "show", f"{rev}:editor/desktop/carrot.toml"))["package"]["version"])


def select(repo, release_tag=None):
    if git_text(repo, "rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("Full tag history required; a shallow checkout cannot prove there is no predecessor")
    head = git_text(repo, "rev-parse", "HEAD^{commit}")
    current = package_version(repo, head)
    base = tuple(map(int, current.partition("-")[0].split(".")))
    if release_tag:
        if release_tag != "v" + current or git_text(repo, "rev-parse", f"refs/tags/{release_tag}^{{commit}}") != head:
            raise ValueError("The candidate tag must identify this exact Studio version and checked-out commit")
    choices = []
    for tag in git_text(repo, "for-each-ref", "--format=%(refname:strip=2)", "refs/tags").splitlines():
        m = STABLE.fullmatch(tag)
        if not m:
            continue
        v = tuple(map(int, m.groups()))
        # On main, the project format may change without bumping the package
        # version yet. Retest the already released projects anyway.
        if v < base or (v == base and not release_tag and "-" not in current):
            oid = git_text(repo, "rev-parse", f"refs/tags/{tag}^{{commit}}")
            if oid != head:
                choices.append((v, tag, oid))
    if not choices:
        return head, current, None
    _, tag, prev = max(choices)
    if package_version(repo, prev) != tag[1:]:
        raise ValueError(f"{tag} does not match the Studio package at its commit")
    return head, current, (tag, prev)


def digest_tree(project):
    result = {}
    for item in project.rglob("*"):
        if item.is_file():
            with item.open("rb") as stream:
                result[item.relative_to(project).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result


def generator_owned(project, path):
    mark = GENERATED_PREFIX.get(path)
    here = project / path
    if mark is None or here.is_symlink() or not here.is_file():
        return False
    with here.open("rb") as stream:
        return stream.read(len(mark)) == mark


def same_authored(project, snapshot, *, changed_record=False, may_refresh=()):
    refreshed = []
    for path, want in snapshot.items():
        if changed_record and path == RECORD:
            continue
        here = project / path
        if not here.is_file() or here.is_symlink():
            raise ValueError(f"Authored file was removed or redirected: {path}")
        with here.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != want:
                if path in may_refresh and generator_owned(project, path):
                    refreshed.append(path)
                else:
                    raise ValueError(f"Authored bytes changed: {path}")
    return sorted(refreshed)


def run(argv, cwd, env):
    p = sp.run(list(map(str, argv)), cwd=cwd, env=env, stdout=sp.PIPE, stderr=sp.STDOUT,
               encoding="utf-8", errors="replace", timeout=900)
    if p.returncode:
        raise RuntimeError(f"{Path(argv[0]).name} {' '.join(map(str, argv[1:]))} failed ({p.returncode}):\n{p.stdout[-5000:]}")
    return p.stdout


def exercise(project, *, studio, compiler, root, env, old, current, source_check, run_cmd=run, stage=lambda _: None):
    """The backup, restarted scene, and child process must all return receipts."""
    stage("freeze-authored-inputs")
    before = digest_tree(project)
    owned = {path for path in before if generator_owned(project, path)}
    if "scene.sprout.json" not in before or (source_check and "carrot.toml" not in before):
        raise ValueError(f"Required authored sample no longer present in the selected tag: {project.name}")
    def ensure_record(folder, ver):
        actual = json.loads((folder / RECORD).read_bytes())
        if actual.get("version") != ver:
            raise ValueError(f"{folder.name}: wrong project engine record")
    env = dict(env, SPROUT_RELEASE_CORPUS=str(root))
    stage("hub-upgrade-and-verify-backup")
    result = run_cmd([studio, "--project", project, "--upgrade-smoke-from", old], root, env)
    values = [json.loads(s) for s in result.splitlines() if s.startswith("{")]
    if len(values) != 1 or values[0].get("previous") != old or values[0].get("current") != current:
        raise ValueError("Studio returned no matching Hub upgrade receipt")
    backup = values[0].get("backup")
    if old != current:
        if not isinstance(backup, str) or not backup:
            raise ValueError("Hub did not return a backup")
        copied = Path(backup).resolve(strict=True)
        if (copied.parent != project.parent or not re.fullmatch(re.escape(project.name) + r"-sprout-backup-[1-9]\d*", copied.name)
                or (copied / ".sprout-backup-incomplete").exists()):
            raise ValueError("Hub returned an unrelated or incomplete backup")
        same_authored(copied, before)
        ensure_record(copied, old)
    elif backup != "":
        raise ValueError("Unchanged versions made a spurious backup")
    ensure_record(project, current)
    # The Hub step only changes the engine selection. Even generated files
    # are still required to be byte-identical before a real build regenerates them.
    same_authored(project, before, changed_record=True)
    if source_check:
        cmd = [compiler, "check", ".", "--offline"]
        if "carrot.lock" in before:
            cmd.append("--locked")
        stage("check-previous-Carrot-source")
        run_cmd(cmd, project, env)
        # Also link the OLD authored source directly, independently of Studio's
        # generated guest glue + loader. Never count type-checking as execution.
        lib = root / "source-preflight.so"  # both hosted gates currently run on Linux
        build = [compiler, "build", "-g", ".", "--offline", "-o", lib]
        if "carrot.lock" in before:
            build.append("--locked")
        stage("link-previous-native-game")
        run_cmd(build, project, env)
        if not lib.is_file() or lib.stat().st_size == 0:
            raise ValueError("The pinned compiler did not produce the native guest preflight library")
    stage("native-studio-open-play-and-restart")
    output = run_cmd([studio, "--project", project, "--play-smoke"], root, env)
    completed = [m for line in output.splitlines() if (m := PLAY.fullmatch(line.strip()))]
    if len(completed) != 1:
        raise ValueError("Studio did not open, play, pause, step, resume, restart and stop a real game process")
    stage("compare-authored-project-after-play")
    refreshed = same_authored(project, before, changed_record=True, may_refresh=owned)
    ensure_record(project, current)
    return dict(trackedFiles=len(before), regeneratedGlue=refreshed, checkedCarrotSource=source_check, linkedCarrotGuest=source_check, checkedBackup=old != current,
                objects=int(completed[0].group(1)), playReceipt=completed[0].group(0))


def qualify(repo, *, release_tag, studio, compiler, engine, packages, env, run_cmd=run, checkpoint=lambda _: None):
    head, current, predecessor = select(repo, release_tag)
    result = dict(schema=1, candidateCommit=head, candidateVersion=current, samples={})
    if predecessor is None:
        return dict(result, status="no-previous-stable-release", priorTag=None)
    tag, prev = predecessor
    details = receipt(compiler, json.loads(git_text(repo, "show", f"{head}:toolchain/carrot.json")))
    result.update(priorTag=tag, priorCommit=prev, compilerCommit=details["commit"], compilerLLVM=details["llvm"])
    with tempfile.TemporaryDirectory(prefix="sprout release compatibility ", ignore_cleanup_errors=True) as tmp:
        corpus = Path(tmp).resolve()
        (corpus / ".sprout-disposable-release-corpus").write_text("Temporary prior-tag qualification copy.\n")
        # No copying from the candidate's demos. Old manifests still resolve
        # ../../packages/game to the CURRENT engine, without editing user source.
        tracked(repo, corpus, SAMPLES, revision=prev)
        shutil.copytree(engine / "packages", corpus / "packages", ignore=shutil.ignore_patterns("target", ".git", "__pycache__"))
        env = dict(env, CARROT_BIN=str(compiler), CARROT_PACKAGES=str(packages), SPROUT_ROOT=str(engine),
                   CARROT_HOME=str(corpus / ".compiler-cache"), PATH=str(compiler.parent) + os.pathsep + env["PATH"],
                   XDG_CONFIG_HOME=str(corpus / ".config"), XDG_DATA_HOME=str(corpus / ".data"))
        for name in SAMPLES:
            current_stage = "open-corpus"
            def stage(label):
                nonlocal current_stage
                current_stage = label
                checkpoint(dict(result, status="in-progress", sample=name, stage=label))
            try:
                result["samples"][name] = exercise(corpus / name, studio=studio, compiler=compiler, root=corpus,
                    env=env, old=tag[1:], current=current, source_check=name == SEED, run_cmd=run_cmd, stage=stage)
            except Exception as exc:
                # The command still fails. Its full original traceback stays in the CI log.
                # Preserve the last stage and only the samples which actually completed.
                first_line = str(exc).splitlines()[:1]
                checkpoint(dict(result, status="failed", sample=name, stage=current_stage,
                                error=(first_line[0][:800] if first_line else type(exc).__name__)))
                raise
    return dict(result, status="passed")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument("--release-tag", help="on release, require this tag to match HEAD and the package version")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--sdk", type=Path, help="qualification of the newly staged native SDK")
    mode.add_argument("--studio", type=Path, help="qualification of an already-built source-tree Studio")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    repo = args.repo.resolve()
    exe = ".exe" if os.name == "nt" else ""
    if args.sdk:
        engine = args.sdk.resolve()
        marker = json.loads((engine / "sprout-install.json").read_bytes())
        if (marker.get("installed") is not True or marker.get("schema") != 1
                or marker.get("engineCommit") != git_text(repo, "rev-parse", "HEAD")):
            raise ValueError("Staged SDK did not come from this checkout")
        studio = engine / "bin" / ("sprout-studio" + exe)
        compiler = engine / "toolchain/bin" / ("carrot" + exe)
        packages = engine / "toolchain/packages"
    else:
        engine = repo
        studio = args.studio.resolve()
        compiler = Path(os.environ["CARROT_BIN"]).resolve()
        packages = Path(os.environ["CARROT_PACKAGES"]).resolve()
    result = qualify(repo, release_tag=args.release_tag, studio=studio, compiler=compiler, engine=engine,
                     packages=packages, env=os.environ.copy(), checkpoint=lambda data: save_report(args.output, data))
    save_report(args.output, result)
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
